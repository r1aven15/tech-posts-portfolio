#!/usr/bin/env python3
"""Бот-приёмщик заказов и помощник по переписке.

Пересылаешь сообщение клиента — создаётся папка заказа с брифом.
Команды дают готовые тексты ответов, чтобы не писать с телефона вручную.

Запуск:  TG_BOT_TOKEN=... python3 scripts/bot_inbox.py
Проверка без сети: python3 scripts/bot_inbox.py --selftest
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from new_order import TEMPLATE, slugify
from reply import build_reply, first_line

ROOT = Path(__file__).resolve().parent.parent
ORDERS = ROOT / "orders"
PORTFOLIO = "https://r1aven15.github.io/tech-posts-portfolio/"

HELP = """Я сохраняю заказы и подсказываю ответы.

Пришли сообщение клиента (можно переслать) — создам заказ и верну вопросы, которые
нужно задать.

Готовые тексты:
/price — ответ про цену
/brief — вопросы клиенту
/done — сдача работы
/refuse — вежливый отказ
/day — 3 новых заказа с готовыми откликами (разные типы задач)
  перешли ответ клиента — подскажу, что написать дальше
/orders — сколько заказов в сессии

Портфолио: {portfolio}"""

PRICE = """Один пост — текст плюс инфографика 1080×1350.
Первый пост для нового канала — бесплатно, дальше зависит от объёма: разовый пост
дороже, пакет на месяц дешевле за штуку.
Скажите, сколько постов в месяц и какой дедлайн на первый, и я назову сумму.
Правка в рамках согласованных цифр — бесплатно."""

BRIEF = """Чтобы не гонять правки, пришлите, пожалуйста:
1. ссылку на товар или карточку;
2. пример поста, который вам нравится;
3. что нельзя писать (конкуренты, обещания, слова);
4. дедлайн и куда публикуем;
5. кто согласовывает финальный текст."""

DONE = """Готово. В сообщении — текст, ниже — картинка 1080×1350.
Что внутри: три-четыре цифры с бытовым переводом, строка «что проверить перед
покупкой», цена и наличие из вашей карточки.
Правки: пишите прямо в сообщении, что поменять. Исходник макета тоже у вас —
цену можно менять без меня."""

REFUSE = """Спасибо, что написали. По этому объёму и срокам я не смогу сделать хорошо,
поэтому не берусь. Если понадобится разбор техники позже — пишите, буду рад."""

SCAM = ("депозит", "взнос", "оплата за доступ", "оплатить доступ", "рейтинг соискателя",
        "ваш рейтинг", "закинуть", "пополнить", "гарантированный доход", "страховой взнос",
        "оплата за трудоустройство", "оплата за регистрацию", "личный кабинет для оплаты")

SCAM_WARNING = """⚠️ Похоже на развод, не плати.

Признаки: просят деньги вперёд — «депозит», «взнос», «рейтинг соискателя».
Нормальные работодатели и агентства платят тебе, а не наоборот.

Что делать:
1. Ни копейки не переводить, даже «для проверки».
2. Не давать номер карты, CVV, коды из СМС, паспорт.
3. Не устанавливать AnyDesk и подобное, не переходить в их «личный кабинет».
4. Заблокировать и пожаловаться на спам.
5. Сохранить переписку — пригодится, если захочешь заявить."""

INTEREST = ("интерес", "готов", "давайт", "сколько", "цена", "стоимост", "срок",
            "беру", "сотруднич", "оплат", "реквизит", "бюджет", "подходит")

READY = """🔔 Похоже, клиент готов обсуждать.

Ответ про деньги:

{price}

Дальше попроси данные, иначе уйдёшь в правки:

{brief}"""

ORDER_ECHO = """Принял. Сообщение сохранено в этом чате, чтобы не потерялось:

{text}

Что уточнить у клиента:
1. ссылка на товар или характеристики;
2. канал, куда публикуем;
3. дедлайн;
4. что нельзя писать.

Примеры подачи: {portfolio}
Первый пост делаю бесплатно."""

ORDER_SAVED = """Принял, заказ сохранён: {folder}

Чтобы я начал, пришли одним сообщением:
1. ссылку на товар или характеристики;
2. канал, куда публикуем;
3. дедлайн;
4. что нельзя писать.

Примеры подачи: {portfolio}
Первый пост делаю бесплатно."""


def make_order(text: str, sender: str = "клиент") -> Path:
    today = date.today()
    base = f"{today}-{slugify(sender)}"
    folder = ORDERS / base
    counter = 2
    while folder.exists():
        folder = ORDERS / f"{base}-{counter}"
        counter += 1
    folder.mkdir(parents=True)
    brief = TEMPLATE.format(client=sender, today=today.isoformat(), source="telegram-бот", slug=base)
    (folder / "brief.md").write_text(f"{brief}\n## Сообщение\n\n{text}\n", encoding="utf-8")
    return folder


SESSION_ORDERS = {"count": 0}
CHAT_FILE = ROOT / "radar" / "chat_id.txt"


def gh_save(path: str, content: str) -> bool:
    """Кладёт файл в репозиторий через API: переживает перезапуск раннера."""
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not token or not repo:
        return False
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    }

    def call(method: str, payload: dict | None = None) -> dict:
        data = json.dumps(payload).encode() if payload else None
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)

    try:
        sha = call("GET").get("sha")
    except Exception:
        sha = None
    payload = {
        "message": f"бот: обновил {path}",
        "content": base64.b64encode(content.encode()).decode(),
    }
    if sha:
        payload["sha"] = sha
    try:
        call("PUT", payload)
        return True
    except Exception:
        return False


def pull_latest() -> None:
    """Подтянуть свежие каналы и скрипты в долгоживущей смене раннера."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    subprocess.run(["git", "pull", "--rebase", "--quiet"], cwd=ROOT, check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def remember_chat(chat_id: int) -> None:
    """Сохраняет chat_id в репозиторий, чтобы рассылка знала, кому писать."""
    try:
        CHAT_FILE.parent.mkdir(parents=True, exist_ok=True)
        if CHAT_FILE.exists() and CHAT_FILE.read_text(encoding="utf-8").strip() == str(chat_id):
            return
        CHAT_FILE.write_text(f"{chat_id}\n", encoding="utf-8")
        gh_save("radar/chat_id.txt", f"{chat_id}\n")
    except OSError:
        pass


def count_orders() -> int:
    return len([p for p in ORDERS.glob("*") if p.is_dir()]) if ORDERS.exists() else 0


STATELESS = os.environ.get("BOT_STATELESS") == "1"
APPLIED = ROOT / "radar" / "applied.json"


MORE = {"inline_keyboard": [[{"text": "Ещё 3 заказа", "callback_data": "more"}]]}


def commit_sent() -> None:
    from push_digest import SENT

    if SENT.exists():
        gh_save("radar/sent.json", SENT.read_text(encoding="utf-8"))


def digest(limit: int = 3) -> list[str]:
    """Следующая порция заказов: те, что ещё не присылали."""
    from push_digest import card, next_batch, remember_sent

    pull_latest()
    items = next_batch(limit)
    if not items:
        return ["Новых заказов нет. Пришлю, когда появятся — или нажми «Ещё 3» позже."]
    remember_sent([item["url"] for item in items])
    commit_sent()
    return [card(item, index) for index, item in enumerate(items, start=1)]


def answer(text: str, sender: str = "клиент") -> str | list[str]:
    """Что ответить на входящее сообщение."""
    command = text.strip().split()[0].lower().split("@")[0] if text.strip() else ""
    if command in ("/start", "/help"):
        return HELP.format(portfolio=PORTFOLIO)
    if command == "/day":
        return digest()
    if command == "/price":
        return PRICE
    if command == "/brief":
        return BRIEF
    if command == "/done":
        return DONE
    if command == "/refuse":
        return REFUSE
    if command == "/orders":
        if STATELESS:
            return f"Заказов в этой сессии: {SESSION_ORDERS['count']}"
        return f"Заказов в папке orders: {count_orders()}"
    lowered = text.lower()
    if any(marker in lowered for marker in SCAM):
        return SCAM_WARNING
    if any(marker in lowered for marker in INTEREST) and len(text) > 20:
        return READY.format(price=PRICE, brief=BRIEF)
    if STATELESS:
        SESSION_ORDERS["count"] += 1
        return ORDER_ECHO.format(text=text[:1500], portfolio=PORTFOLIO)
    folder = make_order(text, sender)
    return ORDER_SAVED.format(folder=folder.relative_to(ROOT), portfolio=PORTFOLIO)


def api(token: str, method: str, payload: dict | None = None) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload or {}).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=70) as response:
        return json.load(response)


def owner_id() -> str | None:
    try:
        return CHAT_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def mark_sent(url: str) -> str:
    from report import mark

    if not url:
        return "Не понял, какой заказ отметить."
    mark(url, "sent")
    if APPLIED.exists():
        gh_save("radar/applied.json", APPLIED.read_text(encoding="utf-8"))
    return f"Записал: откликнулся на {url}\nБольше в дайджест не попадёт."


def handle(update: dict) -> tuple[int | None, str | list[str] | None]:
    callback = update.get("callback_query")
    if callback:
        chat_id = ((callback.get("message") or {}).get("chat") or {}).get("id")
        if chat_id:
            remember_chat(chat_id)
        data = callback.get("data") or ""
        if data.startswith("sent:"):
            return chat_id, mark_sent(data[len("sent:"):])
        return chat_id, digest()

    message = update.get("message") or update.get("edited_message") or {}
    text = message.get("text", "")
    if not text:
        return None, None
    sender = (message.get("from") or {}).get("username") or str(
        (message.get("from") or {}).get("id", "клиент")
    )
    chat_id = (message.get("chat") or {}).get("id")
    if chat_id:
        remember_chat(chat_id)
    return chat_id, answer(text, sender)


def main() -> None:
    if "--selftest" in sys.argv:
        print(answer("/price")[:60], "…")
        print(answer("Нужен пост про робот-пылесос, дедлайн пятница", "selftest")[:80], "…")
        return

    token = os.environ.get("TG_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("нужен TG_BOT_TOKEN от @BotFather")

    minutes = 0
    if "--minutes" in sys.argv:
        minutes = int(sys.argv[sys.argv.index("--minutes") + 1])
    deadline = time.monotonic() + minutes * 60 if minutes else None

    offset = 0
    print(f"бот слушает{' ' + str(minutes) + ' минут' if minutes else ''}", flush=True)
    while deadline is None or time.monotonic() < deadline:
        try:
            updates = api(token, "getUpdates", {"offset": offset, "timeout": 50})
        except Exception as error:  # сеть отвалилась или второй слушатель — ждём
            print("сеть:", error, file=sys.stderr, flush=True)
            time.sleep(5)
            continue
        for update in updates.get("result", []):
            offset = update["update_id"] + 1
            chat_id, reply = handle(update)
            if not chat_id or not reply:
                continue
            callback = update.get("callback_query")
            if callback:
                api(token, "answerCallbackQuery", {"callback_query_id": callback["id"]})
            parts = reply if isinstance(reply, list) else [reply]
            for number, part in enumerate(parts):
                payload = {"chat_id": chat_id, "text": part, "disable_web_page_preview": True}
                if number == len(parts) - 1 and "🎯" in part:
                    payload["reply_markup"] = MORE
                api(token, "sendMessage", payload)
            owner = owner_id()
            if owner and str(chat_id) != owner:
                text = (update.get("message") or {}).get("text", "")
                api(token, "sendMessage", {
                    "chat_id": owner,
                    "text": f"🔔 Пишет клиент (chat {chat_id}):\n\n{text[:800]}",
                })
            first = reply[0] if isinstance(reply, list) else reply
            print("ответ отправлен:", first.splitlines()[0][:60], flush=True)


if __name__ == "__main__":
    main()
