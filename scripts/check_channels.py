#!/usr/bin/env python3
"""Проверяет каналы из radar/channels.txt: живы ли и сколько дают совпадений.

    python3 scripts/check_channels.py           # сводка по всем
    python3 scripts/check_channels.py --dead    # только мёртвые
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import radar

ROOT = Path(__file__).resolve().parent.parent
CHANNELS = ROOT / "radar" / "channels.txt"


def names() -> list[str]:
    lines = CHANNELS.read_text(encoding="utf-8").splitlines()
    return [line.split("#")[0].strip() for line in lines
            if line.strip() and not line.startswith("#")]


def check(name: str, weights: dict[str, int]) -> tuple[str, int, int]:
    page = radar.fetch(name)
    if not page:
        return name, 0, 0
    messages = radar.parse_messages(name, page)
    hits = sum(1 for message in messages if radar.score(message["text"], weights) >= 2)
    return name, len(messages), hits


def main() -> None:
    weights = radar.load_keywords()
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda name: check(name, weights), names()))

    dead = [row for row in rows if row[1] == 0]
    quiet = [row for row in rows if row[1] and row[2] == 0]
    useful = sorted((row for row in rows if row[2]), key=lambda row: -row[2])

    if "--dead" not in sys.argv:
        print(f"Каналов: {len(rows)} · дают заказы: {len(useful)} · "
              f"живые без совпадений: {len(quiet)} · мёртвые: {len(dead)}\n")
        print("Лучшие:")
        for name, posts, hits in useful:
            print(f"  {hits:>2} совпадений из {posts:>2} постов  @{name}")

    if dead:
        print("\nМёртвые или без публичного превью — убрать из channels.txt:")
        for name, _, _ in dead:
            print(f"  @{name}")


if __name__ == "__main__":
    main()
