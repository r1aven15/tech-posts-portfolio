#!/usr/bin/env python3
"""Бот-приёмщик заказов. Пересылаешь ему сообщение клиента — папка заказа создаётся сама.

Запуск:  TG_BOT_TOKEN=123:ABC python3 scripts/bot_inbox.py
Проверка без токена:  python3 scripts/bot_inbox.py --selftest
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from new_order import TEMPLATE, slugify

ROOT = Path(__file__).resolve().parent.parent
ORDERS = ROOT / "orders"
PORTFOLIO = "https://r1aven15.github.io/tech-posts-portfolio/"

ANSWER = """Принял, заказ сохранён.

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


def api(token: str, method: str, payload: dict | None = None) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload or {}).encode()
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=70) as response:
        return json.load(response)


def handle(update: dict) -> str | None:
    message = update.get("message") or update.get("edited_message") or {}
    text = message.get("text", "")
    if not text:
        return None
    sender = (message.get("from") or {}).get("username") or str(
        (message.get("from") or {}).get("id", "клиент")
    )
    folder = make_order(text, sender)
    return f"папка заказа: {folder.relative_to(ROOT)}"


def main() -> None:
    if "--selftest" in sys.argv:
        folder = make_order("Тестовое сообщение клиента: нужен пост про робот-пылесос", "selftest")
        print(f"создано: {folder.relative_to(ROOT)}")
        print((folder / "brief.md").read_text(encoding="utf-8")[-200:])
        return

    token = os.environ.get("TG_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("нужен TG_BOT_TOKEN от @BotFather")

    offset = 0
    print("бот слушает. пересылай сообщения клиентов, Ctrl+C — стоп")
    while True:
        updates = api(token, "getUpdates", {"offset": offset, "timeout": 50})
        for update in updates.get("result", []):
            offset = update["update_id"] + 1
            message = update.get("message") or {}
            chat_id = (message.get("chat") or {}).get("id")
            result = handle(update)
            if chat_id and result:
                api(token, "sendMessage", {"chat_id": chat_id, "text": ANSWER.format(portfolio=PORTFOLIO)})
                print(result)


if __name__ == "__main__":
    main()
