#!/usr/bin/env python3
"""Заказы с площадок: только то, на что можно откликнуться прямо сейчас.

    python3 scripts/radar_web.py            # собрать radar/web.json
    python3 scripts/radar_web.py --print    # показать, что нашлось
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from feeds import fl_ru, kwork
from radar import age_days, load_keywords, score

ROOT = Path(__file__).resolve().parent.parent
RADAR = ROOT / "radar"
OUT = RADAR / "web.json"

MIN_SCORE = 3
SKIP = ("актрис", "озвуч", "диктор", "видеомонтаж", "тикток", "верстк", "сайт визитка",
        "флеш", "разработка сайт", "1с", "парсинг", "автоматизац",
        # не наша компетенция: полноценная разработка
        "figma", "tilda", "тильда", "натяжк", "верстка",
        # разработка, которую не берём
        "сайт-сервис", "разработать сайт", "мобильн", "приложени",
        # заказчик прямо запрещает ИИ — честно проходить мимо
        "без нейросет", "без ии", "нельзя использовать нейросет", "вайбкодер",
        "не рассматриваем ии", "без chatgpt")
MAX_AGE_DAYS = 4
MIN_BUDGET = 400


def main() -> None:
    weights = load_keywords()
    found = []
    items: list[dict] = []
    try:
        items += fl_ru()
    except OSError:
        pass
    items += kwork(pages=3)

    for item in items:
        lowered = item["text"].lower()
        value = score(item["text"], weights)
        if value < MIN_SCORE or any(word in lowered for word in SKIP):
            continue
        if item["budget"] is not None and item["budget"] < MIN_BUDGET:
            continue
        age = age_days(item["date"])
        if age is not None and age > MAX_AGE_DAYS:
            continue
        item["score"] = max(value, 0) + 2
        found.append(item)

    found.sort(key=lambda x: (x["score"], x["date"]), reverse=True)
    OUT.write_text(json.dumps(found, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"проектов: {len(found)} → radar/web.json")
    for item in found[:8]:
        budget = f'{item["budget"]} ₽' if item["budget"] else "бюджет не указан"
        print(f"· {item['title'][:90]} | {budget} | {item['date'][:10]}")
        print(f"  {item['url']}")

    if "--print" in sys.argv:
        return


if __name__ == "__main__":
    main()
