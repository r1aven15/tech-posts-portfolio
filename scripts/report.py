#!/usr/bin/env python3
"""Считает, откуда приходят заказы и что из откликов работает.

    python3 scripts/report.py                      # сводка
    python3 scripts/report.py --sent <url>         # отметить отклик
    python3 scripts/report.py --status <url> won   # итог: ответили / отказали / взяли
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RADAR = ROOT / "radar"
APPLIED = RADAR / "applied.json"

STATUSES = ("sent", "answered", "declined", "won")


def load_applied() -> list[dict]:
    if APPLIED.exists():
        return json.loads(APPLIED.read_text(encoding="utf-8"))
    return []


def save_applied(rows: list[dict]) -> None:
    APPLIED.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def mark(url: str, status: str) -> None:
    rows = load_applied()
    for row in rows:
        if row["url"] == url:
            row["status"] = status
            row["updated"] = date.today().isoformat()
            break
    else:
        rows.append({"url": url, "status": status, "added": date.today().isoformat(),
                     "updated": date.today().isoformat()})
    save_applied(rows)
    print(f"{status}: {url}")


def summary() -> None:
    latest = RADAR / "latest.json"
    leads = json.loads(latest.read_text(encoding="utf-8")) if latest.exists() else []
    applied = load_applied()

    print(f"Лидов в последнем прогоне: {len(leads)}")

    channels = Counter(item.get("channel") or "?" for item in leads)
    if channels:
        print("\nОткуда пришли лиды:")
        for channel, count in channels.most_common(8):
            print(f"  {count:>3}  @{channel.lstrip('@')}")

    budgets = [item["budget"] for item in leads if item.get("budget")]
    if budgets:
        print(f"\nБюджеты: медиана {sorted(budgets)[len(budgets) // 2]} ₽, "
              f"максимум {max(budgets)} ₽, указан у {len(budgets)} из {len(leads)}")

    by_status = Counter(row["status"] for row in applied)
    print("\nОтклики:")
    if not by_status:
        print("  пока ни одного — начните с первой вакансии из radar/latest.md")
    for status in STATUSES:
        if by_status.get(status):
            print(f"  {status:<9} {by_status[status]}")

    sent = by_status.get("sent", 0) + by_status.get("answered", 0) + by_status.get("won", 0)
    won = by_status.get("won", 0)
    if sent:
        print(f"\nКонверсия в заказ: {won}/{sent} = {round(100 * won / sent)}%")

    keywords = RADAR / "keywords.txt"
    if keywords.exists():
        words = [line.strip() for line in keywords.read_text(encoding="utf-8").splitlines()
                 if line.strip() and not line.startswith("#")]
        print(f"\nКлючевых слов в радаре: {len(words)}")


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] == "--sent" and len(args) > 1:
        mark(args[1], "sent")
    elif args and args[0] == "--status" and len(args) > 2:
        if args[2] not in STATUSES:
            raise SystemExit(f"статус должен быть одним из: {', '.join(STATUSES)}")
        mark(args[1], args[2])
    else:
        summary()


if __name__ == "__main__":
    main()
