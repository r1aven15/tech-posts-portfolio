"""Заказы с площадок, где реально можно откликнуться.

FL.ru отдаёт RSS с проектами (заголовок, описание, бюджет, ссылка).
С серверных адресов обычных хостингов он отвечает 403, а с GitHub Actions — 200.
"""
from __future__ import annotations

import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
FL_RSS = "https://www.fl.ru/rss/all.xml"
KWORK = "https://kwork.ru/projects?page={page}"
MSK = timezone(timedelta(hours=3))
BUDGET_RE = re.compile(r"\(Бюджет:\s*([\d\s\u00a0]+)")
TAGS = re.compile(r"<[^>]+>")


def fetch(url: str, timeout: int = 30) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ru"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def clean(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", html.unescape(TAGS.sub(" ", text))).strip()


def fl_ru(limit: int = 100) -> list[dict]:
    data = fetch(FL_RSS)
    root = ET.fromstring(data)
    items = []
    for node in list(root.iter("item"))[:limit]:
        title = clean(node.findtext("title"))
        description = clean(node.findtext("description"))
        link = (node.findtext("link") or "").strip()
        category = clean(node.findtext("category"))
        published = node.findtext("pubDate")
        budget = None
        match = BUDGET_RE.search(title)
        if match:
            budget = int(re.sub(r"\D", "", match.group(1)) or 0)
        try:
            moment = parsedate_to_datetime(published) if published else None
        except (TypeError, ValueError):
            moment = None
        items.append({
            "source": "fl.ru",
            "channel": "fl.ru",
            "title": title,
            "text": f"{title}. {description}",
            "category": category,
            "budget": budget,
            "url": link,
            "date": moment.astimezone(timezone.utc).isoformat() if moment else "",
        })
    return items


def kwork(pages: int = 2, limit: int = 60) -> list[dict]:
    """Заказы покупателей Kwork: публичная лента проектов, вход не нужен."""
    items: list[dict] = []
    for page in range(1, pages + 1):
        try:
            page_html = fetch(KWORK.format(page=page)).decode("utf-8", "ignore")
            start = page_html.index("window.stateData=") + len("window.stateData=")
            data, _ = json.JSONDecoder().raw_decode(page_html[start:])
        except (ValueError, OSError):
            continue
        wants = data.get("wantsListData", {}).get("pagination", {}).get("data", [])
        for want in wants:
            if want.get("status") != "active":
                continue
            name = clean(want.get("name"))
            description = clean(want.get("description"))
            created = want.get("date_create") or ""
            try:
                moment = datetime.fromisoformat(created).replace(tzinfo=MSK).astimezone(timezone.utc)
            except ValueError:
                moment = None
            price = want.get("possiblePriceLimit") or want.get("priceLimit")
            try:
                budget = int(float(price)) if price else None
            except (TypeError, ValueError):
                budget = None
            items.append({
                "source": "kwork",
                "channel": "kwork",
                "title": name,
                "text": f"{name}. {description}",
                "category": str(want.get("category_id") or ""),
                "budget": budget,
                "url": f"https://kwork.ru/projects/{want['id']}/view",
                "date": moment.isoformat() if moment else "",
            })
            if len(items) >= limit:
                return items
    return items
