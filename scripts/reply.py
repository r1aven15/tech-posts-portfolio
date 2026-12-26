"""Сборка текста отклика под конкретную вакансию."""
from __future__ import annotations

import re

PORTFOLIO = "https://r1aven15.github.io/tech-posts-portfolio/"

TEMPLATE = """Здравствуйте! {hook}

Сразу честно: я начинающий фрилансер, иду на удалёнку и поэтому делаю аккуратно —
беру небольшой объём и сдаю в срок.

Примеры подачи (текст + картинка 1080×1350):
{portfolio}

Как работаю: структуру поста и промпты задаю сам, но каждую характеристику сверяю
с карточкой товара, текст вычитываю и правлю руками. Черновик от нейросети без
проверки не отдаю — за содержание отвечаю я.

Готов сделать первый пост по вашему товару бесплатно: посмотрите результат и решите.
Если подача подойдёт — обсудим объём и оплату.

Какой товар взять для теста?"""


def hook(text: str) -> str:
    """Первая строка отклика: цепляемся за то, что просил заказчик."""
    lowered = text.lower()
    if "пакет вакансий" in lowered or "подборка вакансий" in lowered:
        return "По пакету вакансий: беру позицию, где нужен автор постов о товарах и техписатель."
    if "инфографик" in lowered:
        return "Увидел, что нужна инфографика. Делаю её вместе с текстом: цифры и картинка про одно и то же."
    if "карточк" in lowered:
        return "По вакансии с карточками товара."
    if "телеграм" in lowered or "тг-канал" in lowered:
        return "По вакансии автора постов для Telegram-канала."
    if "копирайт" in lowered:
        return "По вакансии копирайтера."
    return "По вакансии автора постов."


def build_reply(text: str, portfolio: str = PORTFOLIO) -> str:
    return TEMPLATE.format(hook=hook(text), portfolio=portfolio)


def first_line(text: str, limit: int = 70) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned[:limit] + ("…" if len(cleaned) > limit else "")
