#!/usr/bin/env python3
"""Собирает index.html и таблицу в README из папок posts/*/post.md."""
from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "posts"
TEMPLATE = ROOT / "assets" / "gallery.template.html"
README = ROOT / "README.md"

CARD = """    <article class="work" id="work-{num}">
      <a class="work-cover" href="posts/{slug}/cover.png">
        <img src="posts/{slug}/cover.png" alt="{alt}" loading="lazy" width="{w}" height="{h}">
      </a>
      <div class="work-body">
        <p class="work-tag">{tag}</p>
        <h3>{title}</h3>
        <dl class="work-cells">
          <div><dt>формат</dt><dd>{format}</dd></div>
          <div><dt>в комплекте</dt><dd>png + текст</dd></div>
          <div><dt>тип</dt><dd>{kind}</dd></div>
        </dl>
        <div class="work-text" id="text-{num}">{body}</div>
        <div class="work-actions">
          <button type="button" data-copy="text-{num}">скопировать текст</button>
          <button type="button" data-expand="work-{num}" aria-expanded="false" aria-controls="text-{num}">читать текст</button>
          <a href="posts/{slug}/post.md">открыть .md</a>
        </div>
      </div>
    </article>"""


def parse_post(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    if raw.startswith("---"):
        _, head, raw = raw.split("---", 2)
        for line in head.strip().splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()

    body = raw.strip()
    if body.startswith("# "):
        title, _, body = body.partition("\n")
        title = title[2:].strip()
    else:
        title = path.parent.name
        body = body.strip()

    size = path.parent / "cover.size"
    if size.exists():
        w, h = size.read_text(encoding="utf-8").strip().split("x")
    else:
        w, h = "1080", "1350"

    return {
        "slug": path.parent.name,
        "w": w,
        "h": h,
        "format": f"{w}×{h}",
        "kind": meta.get("kind", "инфографика"),
        "title": title,
        "tag": meta.get("tag", ""),
        "product": meta.get("product", ""),
        "body": body,
    }


def body_to_html(text: str) -> str:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out = []
    for paragraph in paragraphs:
        escaped = html.escape(paragraph).replace("\n", "\n")
        escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
        out.append(escaped)
    return "\n\n".join(out)


def plural(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "пример"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "примера"
    return "примеров"


def main() -> None:
    posts = [parse_post(p) for p in sorted(POSTS.glob("*/post.md"))]
    if not posts:
        raise SystemExit("нет постов в posts/")

    cards = []
    rows = []
    for index, post in enumerate(posts, start=1):
        num = f"{index:02d}"
        cards.append(
            CARD.format(
                slug=post["slug"],
                num=num,
                tag=html.escape(post["tag"]),
                title=html.escape(post["title"]),
                title_attr=html.escape(post["title"]),
                alt=html.escape(f"{post['kind']}: {post['title']}"),
                w=post["w"],
                h=post["h"],
                format=post["format"],
                kind=html.escape(post["kind"]),
                body=body_to_html(post["body"]),
            )
        )
        rows.append(
            f"| {num} | {post['title']} | [text](posts/{post['slug']}/post.md) "
            f"| [png](posts/{post['slug']}/cover.png) |"
        )

    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{POSTS}}", "\n\n".join(cards))
    page = page.replace("{{COUNT}}", f"{len(posts)} {plural(len(posts))}")
    (ROOT / "index.html").write_text(page, encoding="utf-8")

    readme = README.read_text(encoding="utf-8")
    table = "| № | Пост | Текст | Инфографика |\n|---|---|---|---|\n" + "\n".join(rows)
    readme = re.sub(
        r"<!-- posts:start -->.*?<!-- posts:end -->",
        f"<!-- posts:start -->\n{table}\n<!-- posts:end -->",
        readme,
        flags=re.S,
    )
    README.write_text(readme, encoding="utf-8")

    print(f"собрано {len(posts)} постов: index.html, README")


if __name__ == "__main__":
    main()
