#!/usr/bin/env python3
"""Создаёт папку заказа с брифом: python3 scripts/new_order.py "Имя клиента"."""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDERS = ROOT / "orders"

TEMPLATE = """# Заказ: {client}

Дата: {today}
Источник: {source}

## Бриф

- Товар:
- Ссылка на карточку:
- Канал / площадка:
- Цель поста:
- Аудитория:
- Тон:
- Обязательное (цена, наличие, промокод):
- Запреты:
- Формат и размер картинки:
- Дедлайн:
- Кто согласовывает:

## Переписка

<!-- вставить сообщение клиента как есть -->

## Работа

- [ ] бриф заполнен
- [ ] цифры сверены с карточкой
- [ ] текст черновик
- [ ] картинка собрана (`./scripts/render.sh {slug}`)
- [ ] отправлено клиенту
- [ ] правки внесены
- [ ] согласовано и переданы файлы
- [ ] оплата получена
"""


def slugify(value: str) -> str:
    value = value.lower().replace("ё", "е")
    value = re.sub(r"[^a-zа-я0-9]+", "-", value).strip("-")
    return value[:40] or "order"


def main() -> None:
    client = " ".join(sys.argv[1:]).strip() or "без имени"
    source = sys.stdin.readline().strip() if not sys.stdin.isatty() else ""
    today = date.today()
    slug = f"{today}-{slugify(client)}"
    folder = ORDERS / slug

    if folder.exists():
        raise SystemExit(f"папка уже есть: {folder.relative_to(ROOT)}")

    folder.mkdir(parents=True)
    (folder / "brief.md").write_text(
        TEMPLATE.format(client=client, today=today.isoformat(), source=source or "—", slug=slug),
        encoding="utf-8",
    )
    print(f"создано: {(folder / 'brief.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
