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

from reply import build_offer, build_reply, detect_kind, first_line

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "radar" / "latest.json"
WEB = ROOT / "radar" / "web.json"
SENT = ROOT / "radar" / "sent.json"
LIMIT = 3


def run_radar() -> list[dict]:
    """Сначала площадки с кнопкой «откликнуться», потом Telegram-каналы."""
    items: list[dict] = []
    try:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "radar_web.py")],
            check=True, cwd=ROOT, stdout=subprocess.DEVNULL,
        )
        items = json.loads(WEB.read_text(encoding="utf-8"))
    except (subprocess.CalledProcessError, OSError, ValueError):
        items = []
    try:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "radar.py"), "--days", "14"],
            check=True, cwd=ROOT, stdout=subprocess.DEVNULL,
        )
        items += json.loads(DATA.read_text(encoding="utf-8"))
    except (subprocess.CalledProcessError, OSError, ValueError):
        pass
    return items


def load_sent() -> list[str]:
    if SENT.exists():
        return json.loads(SENT.read_text(encoding="utf-8"))
    return []


def card(item: dict, index: int) -> str:
    date = item["date"][:10] if item.get("date") else ""
    web = item.get("source") == "fl.ru"
    place = "FL.ru" if web else f"@{item['channel']}"
    budget = ""
    if item.get("budget"):
        budget = f" · {item['budget']:,} ₽".replace(",", " ")
    head = f"{index}. {place} · {date}{budget}\n" if date else f"{index}. {place}{budget}\n"
    body = first_line(item.get("title") or item["text"], 200) if web else first_line(item["text"], 220)
    kind = item.get("kind") or detect_kind(item["text"])
    head = f"{head}Тип задачи: {kind}\n"
    reply = build_offer(item["text"]) if web else build_reply(item["text"])
    return (
        f"🎯 {head}"
        f"{body}\n\n"
        f"Открыть: {item['url']}\n\n"
        f"Готовый отклик, копируй целиком:\n"
        f"————————\n{reply}"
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


def next_batch(limit: int = LIMIT) -> list[dict]:
    """Следующая порция: разные типы задач, без повторов."""
    items = run_radar()
    sent = set(load_sent())
    fresh = [item for item in items if item["url"] and item["url"] not in sent]
    picked: list[dict] = []
    kinds: set[str] = set()
    for item in fresh:
        kind = detect_kind(item["text"])
        if kind in kinds:
            continue
        item["kind"] = kind
        picked.append(item)
        kinds.add(kind)
        if len(picked) == limit:
            return picked
    for item in fresh:
        if len(picked) == limit:
            break
        if item not in picked:
            item.setdefault("kind", detect_kind(item["text"]))
            picked.append(item)
    return picked


def remember_sent(urls: list[str]) -> None:
    if not urls:
        return
    sent = load_sent()
    SENT.parent.mkdir(parents=True, exist_ok=True)
    SENT.write_text(json.dumps(sent + urls, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    dry = "--dry" in sys.argv
    fresh = next_batch()
    if not fresh:
        print("новых вакансий нет")
        return

    token = os.environ.get("TG_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TG_CHAT_ID", "").strip()
    urls: list[str] = []
    for index, item in enumerate(fresh, start=1):
        text = card(item, index)
        if dry or not (token and chat_id):
            print(text[:400], "\n…\n")
            continue
        send(token, chat_id, text)
        urls.append(item["url"])
        print("отправлено:", item["url"])

    if not dry and token and chat_id:
        remember_sent(urls)


if __name__ == "__main__":
    main()
