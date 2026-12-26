#!/usr/bin/env python3
"""Бот-приёмщик заказов и помощник по переписке.

Пересылаешь сообщение клиента — создаётся папка заказа с брифом.
Команды дают готовые тексты ответов, чтобы не писать с телефона вручную.

Запуск:  TG_BOT_TOKEN=... python3 scripts/bot_inbox.py
Проверка без сети: python3 scripts/bot_inbox.py --selftest
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from new_order import TEMPLATE, slugify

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
/orders — сколько заказов в работе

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


def count_orders() -> int:
    return len([p for p in ORDERS.glob("*") if p.is_dir()]) if ORDERS.exists() else 0


STATELESS = os.environ.get("BOT_STATELESS") == "1"


def answer(text: str, sender: str = "клиент") -> str:
    """Что ответить на входящее сообщение."""
    command = text.strip().split()[0].lower().split("@")[0] if text.strip() else ""
    if command in ("/start", "/help"):
        return HELP.format(portfolio=PORTFOLIO)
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


def handle(update: dict) -> tuple[int | None, str | None]:
    message = update.get("message") or update.get("edited_message") or {}
    text = message.get("text", "")
    if not text:
        return None, None
    sender = (message.get("from") or {}).get("username") or str(
        (message.get("from") or {}).get("id", "клиент")
    )
    return (message.get("chat") or {}).get("id"), answer(text, sender)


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
        except Exception as error:  # сеть отвалилась — ждём и пробуем снова
            print("сеть:", error, file=sys.stderr)
            continue
        for update in updates.get("result", []):
            offset = update["update_id"] + 1
            chat_id, reply = handle(update)
            if chat_id and reply:
                api(token, "sendMessage", {"chat_id": chat_id, "text": reply})
                print("ответ отправлен:", reply.splitlines()[0][:60], flush=True)


if __name__ == "__main__":
    main()
