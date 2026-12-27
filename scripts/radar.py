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
from datetime import datetime
from pathlib import Path

from reply import build_reply, first_line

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


def age_days(date_str: str) -> int | None:
    if not date_str:
        return None
    try:
        moment = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (datetime.now(moment.tzinfo) - moment).days


def score(text: str, weights: dict[str, int]) -> int:
    lowered = text.lower()
    total = 0
    for word, weight in weights.items():
        if word in lowered:
            if weight < 0:
                return -1
            total += weight
    return total


PANEL = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><title>Радар вакансий</title>
<style>
  body {{ background:#0a0c10; color:#e8e4dc; font:16px/1.55 -apple-system,Segoe UI,Roboto,sans-serif;
         margin:0; padding:32px 20px 64px; }}
  h1 {{ font-size:26px; margin:0 0 6px; }}
  .sub {{ color:#8d94a1; margin-bottom:28px; }}
  .card {{ border:1px solid #22262f; border-radius:14px; padding:18px 20px; margin-bottom:16px;
           background:#0f1218; }}
  .meta {{ color:#8d94a1; font-size:13px; letter-spacing:.04em; text-transform:uppercase; }}
  .text {{ white-space:pre-wrap; margin:10px 0 16px; }}
  .row {{ display:flex; gap:10px; flex-wrap:wrap; }}
  button, a.btn {{ font:inherit; font-size:14px; padding:9px 16px; border-radius:999px;
        border:1px solid #2c3240; background:#151a22; color:#e8e4dc; cursor:pointer;
        text-decoration:none; }}
  button:hover, a.btn:hover {{ border-color:#ff6a2b; color:#ff6a2b; }}
  button.done {{ border-color:#2f8f4e; color:#66d68a; }}
  textarea {{ position:absolute; left:-9999px; }}
</style></head><body>
<h1>Радар вакансий</h1>
<div class="sub">{date} · совпадений: {count} · порог: {threshold}</div>
{cards}
<script>
document.querySelectorAll('button[data-copy]').forEach(function (b) {{
  b.addEventListener('click', function () {{
    var box = document.getElementById('c-' + b.dataset.copy);
    box.select();
    var ok = false;
    try {{ ok = document.execCommand('copy'); }} catch (e) {{ ok = false; }}
    if (navigator.clipboard && !ok) {{
      navigator.clipboard.writeText(box.value).then(function () {{
        b.textContent = 'Скопировано'; b.classList.add('done');
      }});
      return;
    }}
    if (ok) {{ b.textContent = 'Скопировано'; b.classList.add('done'); }}
    else {{ b.textContent = 'Выдели текст ниже'; }}
  }});
}});
</script></body></html>"""

CARD = """<div class="card">
  <div class="meta">@{channel} · {date} · {score} балла</div>
  <div class="text">{text}</div>
  <div class="row">
    <a class="btn" href="{url}" target="_blank" rel="noopener">Открыть вакансию</a>
    <button data-copy="{idx}">Скопировать отклик</button>
  </div>
  <textarea id="c-{idx}" readonly>{reply}</textarea>
</div>"""


def write_panel(found: list[dict]) -> None:
    cards = []
    for index, message in enumerate(found):
        age = age_days(message["date"])
        cards.append(
            CARD.format(
                idx=index,
                channel=message["channel"],
                date=f'{message["date"][:10]} · {age} дн. назад' if message["date"] else "—",
                score=message["score"],
                text=html.escape(message["text"][:700]),
                url=message["url"],
                reply=html.escape(build_reply(message["text"])),
            )
        )
    fresh = sum(1 for m in found if (age_days(m["date"]) or 999) <= 30)
    page = PANEL.format(
        date=datetime.now().strftime("%d.%m.%Y %H:%M"),
        count=f"{len(found)} (свежих до 30 дней: {fresh})",
        threshold="2",
        cards="\n".join(cards) or '<div class="card">Ничего не найдено</div>',
    )
    (RADAR / "panel.html").write_text(page, encoding="utf-8")


def main() -> None:
    args = sys.argv[1:]
    min_score = int(args[0]) if args and not args[0].startswith("--") else 2
    max_age = 14
    for index, arg in enumerate(args):
        if arg == "--days":
            max_age = int(args[index + 1])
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
            age = age_days(message["date"])
            if max_age and age is not None and age > max_age:
                continue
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

    write_panel(found)
    print(f"\nГотово: {len(found)} совпадений → radar/latest.md, radar/panel.html")
    for message in found[:5]:
        print(f"· @{message['channel']}: {message['text'][:110]}")


if __name__ == "__main__":
    main()
