#!/usr/bin/env python3
"""Готовит текст отклика по вакансии из radar/latest.json.

    python3 scripts/make_reply.py 1        # первая вакансия из отчёта
    python3 scripts/make_reply.py --url https://t.me/channel/123
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from reply import build_reply, first_line

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "radar" / "latest.json"
OUTBOX = ROOT / "outbox"


def load() -> list[dict]:
    if not DATA.exists():
        raise SystemExit("сначала запустите: python3 scripts/radar.py")
    return json.loads(DATA.read_text(encoding="utf-8"))


def main() -> None:
    args = sys.argv[1:]
    items = load()
    if not items:
        raise SystemExit("в отчёте нет вакансий")

    if args and args[0] == "--url":
        target = args[1]
        match = next((m for m in items if m["url"] == target), None)
        if not match:
            raise SystemExit("такой ссылки нет в отчёте")
    else:
        index = int(args[0]) - 1 if args else 0
        match = items[index]

    reply = build_reply(match["text"])
    OUTBOX.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", match["channel"] + "-" + match["url"].rsplit("/", 1)[-1])
    path = OUTBOX / f"{date.today():%Y-%m-%d}-{slug.strip('-')}.md"

    header = (
        f"# Отклик: @{match['channel']}\n\n"
        f"Вакансия: {first_line(match['text'], 120)}\n\n"
        f"Ссылка: {match['url']}\n\n---\n\n"
    )
    path.write_text(header + reply + "\n", encoding="utf-8")

    print(f"→ {match['url']}")
    print(f"сохранено: {path.relative_to(ROOT)}\n")
    print(reply)


if __name__ == "__main__":
    main()
