#!/usr/bin/env python3
"""Ищет вакансии в публичных Telegram-каналах через веб-превью t.me/s/<канал>.

Каналы задаются в radar/channels.txt, слова — в radar/keywords.txt.
Пишет отчёт в radar/report-YYYY-MM-DD.md и radar/latest.md, сырые данные — в JSON.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RADAR = ROOT / "radar"
CHANNELS = RADAR / "channels.txt"
KEYWORDS = RADAR / "keywords.txt"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

MESSAGE_SPLIT = re.compile(r'<div class="tgme_widget_message_wrap')
TEXT_RE = re.compile(
    r'<div class="tgme_widget_message_text js-message_text"[^>]*>(.*?)</div>', re.S
)
TIME_RE = re.compile(r'<time datetime="([^"]+)"')
POST_RE = re.compile(r'data-post="([^"]+)"')
TAG_RE = re.compile(r"<[^>]+>")


def read_list(path: Path) -> list[str]:
    if not path.exists():
        raise SystemExit(f"нет файла {path.relative_to(ROOT)}")
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            items.append(line)
    return items


def load_keywords() -> dict[str, int]:
    """Строка «слово: вес»; вес по умолчанию 1, минус — стоп-слово."""
    weights: dict[str, int] = {}
    for raw in read_list(KEYWORDS):
        word, _, weight = raw.partition(":")
        weights[word.strip().lower()] = int(weight.strip() or 1) if weight else 1
    return weights


def fetch(channel: str) -> str | None:
    url = f"https://t.me/s/{channel.lstrip('@')}"
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"  ! {channel}: {error}", file=sys.stderr)
        return None


def clean(fragment: str) -> str:
    text = TAG_RE.sub(" ", fragment)
    text = html.unescape(text)
    return re.sub(r"[ \t]+", " ", text).strip()


def parse_messages(channel: str, page: str) -> list[dict]:
    messages = []
    for block in MESSAGE_SPLIT.split(page)[1:]:
        text_match = TEXT_RE.search(block)
        if not text_match:
            continue
        text = clean(text_match.group(1))
        if not text:
            continue
        time_match = TIME_RE.search(block)
        post_match = POST_RE.search(block)
        messages.append(
            {
                "channel": channel.lstrip("@"),
                "text": text,
                "date": time_match.group(1) if time_match else "",
                "url": f"https://t.me/{post_match.group(1)}" if post_match else "",
            }
        )
    return messages


def score(text: str, weights: dict[str, int]) -> int:
    lowered = text.lower()
    total = 0
    for word, weight in weights.items():
        if word in lowered:
            if weight < 0:
                return -1
            total += weight
    return total


def main() -> None:
    min_score = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    channels = read_list(CHANNELS)
    weights = load_keywords()

    found: list[dict] = []
    for channel in channels:
        print(f"→ {channel}")
        page = fetch(channel)
        if not page:
            continue
        messages = parse_messages(channel, page)
        if not messages:
            print("  нет публичных сообщений (канал закрыт или без превью)")
            continue
        for message in messages:
            value = score(message["text"], weights)
            if value >= min_score:
                message["score"] = value
                found.append(message)
        print(f"  {len(messages)} сообщений, совпадений: {sum(1 for m in found if m['channel'] == channel)}")
        time.sleep(1)

    found.sort(key=lambda m: (m["score"], m["date"]), reverse=True)
    now = datetime.now().astimezone()

    lines = [
        f"# Радар вакансий — {now:%d.%m.%Y %H:%M}",
        "",
        f"Проверено каналов: {len(channels)}. Совпадений: {len(found)}.",
        "",
    ]
    for message in found:
        date = message["date"][:16].replace("T", " ") if message["date"] else "—"
        lines += [
            f"## @{message['channel']} · {date} · {message['score']} балла",
            "",
            message["text"][:900],
            "",
            f"[Открыть сообщение]({message['url']})" if message["url"] else "",
            "",
        ]
    if not found:
        lines.append("Ничего подходящего. Добавьте каналы или снизьте порог.")

    report = "\n".join(lines).strip() + "\n"
    (RADAR / f"report-{now:%Y-%m-%d}.md").write_text(report, encoding="utf-8")
    (RADAR / "latest.md").write_text(report, encoding="utf-8")
    (RADAR / "latest.json").write_text(
        json.dumps(found, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"\nГотово: {len(found)} совпадений → radar/latest.md")
    for message in found[:5]:
        print(f"· @{message['channel']}: {message['text'][:110]}")


if __name__ == "__main__":
    main()
