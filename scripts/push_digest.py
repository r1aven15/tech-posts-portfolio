#!/usr/bin/env python3
"""Ищет вакансии и присылает в Telegram готовые отклики.

    TG_BOT_TOKEN=... TG_CHAT_ID=... python3 scripts/push_digest.py
    python3 scripts/push_digest.py --dry      # показать, что отправилось бы
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

from reply import build_reply, first_line

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "radar" / "latest.json"
SENT = ROOT / "radar" / "sent.json"
LIMIT = 3


def run_radar() -> None:
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "radar.py"), "--days", "14"],
        check=True,
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
    )


def load_sent() -> list[str]:
    if SENT.exists():
        return json.loads(SENT.read_text(encoding="utf-8"))
    return []


def card(item: dict, index: int) -> str:
    date = item["date"][:10] if item.get("date") else ""
    head = f"{index}. @{item['channel']} · {date}\n" if date else f"{index}. @{item['channel']}\n"
    return (
        f"🎯 {head}"
        f"{first_line(item['text'], 220)}\n\n"
        f"Вакансия: {item['url']}\n\n"
        f"Готовый отклик, копируй целиком:\n"
        f"————————\n{build_reply(item['text'])}"
    )


def send(token: str, chat_id: str, text: str) -> None:
    payload = json.dumps({"chat_id": chat_id, "text": text, "disable_web_page_preview": True}).encode()
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        json.load(response)


def main() -> None:
    dry = "--dry" in sys.argv
    run_radar()
    items = json.loads(DATA.read_text(encoding="utf-8"))
    sent = load_sent()
    fresh = [item for item in items if item["url"] and item["url"] not in sent][:LIMIT]

    if not fresh:
        print("новых вакансий нет")
        return

    token = os.environ.get("TG_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TG_CHAT_ID", "").strip()
    for index, item in enumerate(fresh, start=1):
        text = card(item, index)
        if dry or not (token and chat_id):
            print(text[:400], "\n…\n")
            continue
        send(token, chat_id, text)
        sent.append(item["url"])
        print("отправлено:", item["url"])

    if not dry and token and chat_id:
        SENT.write_text(json.dumps(sent, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
