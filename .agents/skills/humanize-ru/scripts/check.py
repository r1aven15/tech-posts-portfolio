#!/usr/bin/env python3
"""Ищет машинные штампы и тяжёлые места в русском тексте. Не правит, только показывает."""
import re
import sys
from pathlib import Path

STOP = [
    "в мире, где", "в современном мире", "не просто", "давайте разберёмся", "важно отметить",
    "стоит подчеркнуть", "играет ключевую роль", "является", "данный", "данное", "данные о",
    "осуществля", "в рамках", "на сегодняшний день", "широкий спектр", "неотъемлемая часть",
    "уникальн", "инновационн", "комплексное решение", "индивидуальный подход",
    "команда профессионалов", "гибкая система", "погрузимся", "путешествие", "экосистем",
    "синерги", "бесшовн", "масштабиру", "это не ", "в конце дня", "даёт вам возможность",
    "делает разницу", "высокое качество", "широкие возможности", "лидер рынка",
]

SENTENCE = re.compile(r"[^.!?…]+[.!?…]?", re.M)


def sentences(text):
    for match in SENTENCE.finditer(text):
        chunk = match.group().strip()
        if len(chunk.split()) > 2:
            yield chunk


def words(chunk):
    return len(re.findall(r"[\w\-]+", chunk))


def check(text):
    lines = text.splitlines()
    problems = []

    for index, line in enumerate(lines, 1):
        low = line.lower()
        for phrase in STOP:
            if phrase in low:
                problems.append(("штамп", index, phrase.strip(), line.strip()))

    for chunk in sentences(text):
        size = words(chunk)
        if size > 30:
            problems.append(("длинное предложение", None, f"{size} слов", chunk[:90] + "…"))

    dashes = text.count("—")
    if dashes > max(2, len(lines) // 12):
        problems.append(("тире", None, f"{dashes} шт", "не больше одного на абзац"))

    passive = len(re.findall(r"\b(был[аио]?|будет|были)\s+\w+(н|т)\w*\b", text, re.I))
    if passive > 2:
        problems.append(("пассив", None, f"{passive}", "заменить на глагол в личной форме"))

    return problems


def main():
    if len(sys.argv) < 2:
        text = sys.stdin.read()
        name = "stdin"
    else:
        path = Path(sys.argv[1])
        text = path.read_text(encoding="utf-8")
        name = path.name

    problems = check(text)
    if not problems:
        print(f"{name}: чисто, штампов не нашёл")
        return 0

    print(f"{name}: {len(problems)} замечаний\n")
    for kind, line, found, context in problems:
        where = f"строка {line}" if line else "—"
        print(f"{kind:<20} {where:<12} {found}")
        if context:
            print(f"{'':<34}{context}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
