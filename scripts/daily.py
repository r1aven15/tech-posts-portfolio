#!/usr/bin/env python3
"""Пачка откликов на день: 3 вакансии по умолчанию.

    python3 scripts/daily.py        # 3 отклика
    python3 scripts/daily.py 5      # пять

Повторно одну и ту же вакансию не предлагает: список обработанных — outbox/done.json.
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
DONE = OUTBOX / "done.json"


def load_done() -> dict[str, str]:
    if DONE.exists():
        return json.loads(DONE.read_text(encoding="utf-8"))
    return {}


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    if not DATA.exists():
        raise SystemExit("сначала: python3 scripts/radar.py")
    items = json.loads(DATA.read_text(encoding="utf-8"))
    done = load_done()
    OUTBOX.mkdir(exist_ok=True)

    picked = [item for item in items if item["url"] and item["url"] not in done][:count]
    if not picked:
        print("новых вакансий нет — обнови радар или добавь каналы")
        return

    for item in picked:
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", item["channel"] + "-" + item["url"].rsplit("/", 1)[-1]).strip("-")
        path = OUTBOX / f"{date.today():%Y-%m-%d}-{slug}.md"
        header = (
            f"# Отклик: @{item['channel']}\n\n"
            f"Вакансия: {first_line(item['text'], 120)}\n\n"
            f"Ссылка: {item['url']}\n\n---\n\n"
        )
        path.write_text(header + build_reply(item["text"]) + "\n", encoding="utf-8")
        done[item["url"]] = str(path.relative_to(ROOT))
        print(f"· {item['url']}\n  → {path.relative_to(ROOT)}")

    DONE.write_text(json.dumps(done, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nготово откликов: {len(picked)}. Открывай файлы по очереди, копируй текст, отправляй.")


if __name__ == "__main__":
    main()
