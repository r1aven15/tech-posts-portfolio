#!/usr/bin/env python3
"""Собирает страницу инструкции из ИНСТРУКЦИЯ.md.

    python3 scripts/md_page.py
"""
from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "ИНСТРУКЦИЯ.md"
TARGET = ROOT / "instrukciya" / "index.html"


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def table(rows: list[str]) -> str:
    cells = [[cell.strip() for cell in row.strip().strip("|").split("|")] for row in rows]
    head, body = cells[0], [row for row in cells[1:] if not set("".join(row)) <= set("-: ")]
    out = ["<table><thead><tr>"]
    out += [f"<th>{inline(cell)}</th>" for cell in head]
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def convert(markdown: str) -> tuple[str, list[tuple[str, str]]]:
    lines = markdown.splitlines()
    out: list[str] = []
    toc: list[tuple[str, str]] = []
    index = 0
    counter = 0

    while index < len(lines):
        line = lines[index]

        if line.startswith("```"):
            index += 1
            block: list[str] = []
            while index < len(lines) and not lines[index].startswith("```"):
                block.append(lines[index])
                index += 1
            index += 1
            out.append("<pre><code>" + html.escape("\n".join(block)) + "</code></pre>")
            continue

        if line.startswith("|"):
            rows: list[str] = []
            while index < len(lines) and lines[index].startswith("|"):
                rows.append(lines[index])
                index += 1
            out.append(table(rows))
            continue

        heading = re.match(r"^(#{1,3})\s+(.*)", line)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            counter += 1
            anchor = f"s{counter}"
            if level == 2:
                toc.append((anchor, text))
            out.append(f'<h{level} id="{anchor}">{inline(text)}</h{level}>')
            index += 1
            continue

        if line.startswith("- "):
            out.append("<ul>")
            while index < len(lines) and lines[index].startswith("- "):
                out.append(f"<li>{inline(lines[index][2:])}</li>")
                index += 1
            out.append("</ul>")
            continue

        if re.match(r"^\d+\.\s", line):
            out.append("<ol>")
            while index < len(lines) and re.match(r"^\d+\.\s", lines[index]):
                out.append(f"<li>{inline(re.sub(r'^\d+\.\s', '', lines[index]))}</li>")
                index += 1
            out.append("</ol>")
            continue

        if not line.strip():
            index += 1
            continue

        paragraph: list[str] = []
        while index < len(lines) and lines[index].strip() and not re.match(
            r"^(#{1,3}\s|\||- |\d+\.\s|```)", lines[index]
        ):
            paragraph.append(lines[index].strip())
            index += 1
        out.append(f"<p>{inline(' '.join(paragraph))}</p>")

    return "\n".join(out), toc


PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Инструкция: бот, радар заказов, портфолио</title>
<meta name="description" content="Как пользоваться ботом, радаром заказов и портфолио: первый запуск, ежедневные действия, что делать когда клиент написал.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' fill='%23e4552a'/%3E%3Crect x='9' y='14' width='14' height='3' fill='%23f2eee4'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Literata:opsz,wght@7..72,400;7..72,600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root {
    --ink: #101215; --paper: #f2eee4; --muted: #a8a49b; --dim: #8a8780;
    --signal: #e4552a; --rule: rgba(242, 238, 228, .16);
    --display: 'Literata', Georgia, serif; --data: 'IBM Plex Mono', monospace;
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: var(--ink); color: var(--paper); font-family: var(--display); line-height: 1.65; }
  a { color: var(--paper); text-decoration-color: var(--signal); text-underline-offset: 3px; }
  a:hover { color: var(--signal); }
  :focus-visible { outline: 2px solid var(--signal); outline-offset: 3px; }
  .wrap { width: min(880px, 100% - 32px); margin: 0 auto; }
  header { border-bottom: 1px solid var(--rule); }
  .bar { display: flex; align-items: center; height: 60px; gap: 16px; }
  .bar a { font-family: var(--data); font-size: 12px; color: var(--muted); text-decoration: none; }
  .bar a:hover { color: var(--paper); }
  .bar span { margin-left: auto; font-family: var(--data); font-size: 11px; color: var(--dim); }
  .head { padding: 44px 0 8px; }
  h1 { font-size: clamp(28px, 4vw, 44px); font-weight: 600; letter-spacing: -.02em; line-height: 1.1; }
  .lead { color: var(--muted); margin-top: 14px; max-width: 60ch; }
  nav.toc { margin: 30px 0 8px; padding: 18px 0; border-top: 1px solid var(--rule); border-bottom: 1px solid var(--rule); }
  nav.toc b { display: block; font-family: var(--data); font-size: 11px; color: var(--dim); margin-bottom: 10px; text-transform: uppercase; letter-spacing: .08em; }
  nav.toc ol { list-style: none; counter-reset: toc; display: grid; grid-template-columns: 1fr 1fr; gap: 4px 24px; }
  nav.toc li { counter-increment: toc; font-size: 15px; }
  nav.toc li::before { content: counter(toc) ". "; font-family: var(--data); font-size: 11px; color: var(--signal); }
  nav.toc a { text-decoration: none; color: var(--muted); }
  nav.toc a:hover { color: var(--paper); }
  main { padding: 10px 0 60px; }
  h2 { font-size: clamp(20px, 2.6vw, 27px); font-weight: 600; letter-spacing: -.01em; margin: 44px 0 14px; padding-top: 22px; border-top: 1px solid var(--rule); }
  main h2:first-of-type { margin-top: 26px; border-top: 0; padding-top: 0; }
  h3 { font-size: 18px; font-weight: 600; margin: 26px 0 10px; }
  p { margin: 12px 0; color: #ddd8cd; }
  ul, ol { margin: 12px 0 12px 22px; color: #ddd8cd; }
  li { margin: 6px 0; }
  strong { color: var(--paper); }
  code { font-family: var(--data); font-size: 13px; background: rgba(242, 238, 228, .08); padding: 1px 5px; }
  pre { background: rgba(242, 238, 228, .05); border: 1px solid var(--rule); padding: 16px; overflow-x: auto; margin: 16px 0; }
  pre code { background: none; padding: 0; font-size: 13px; line-height: 1.6; color: #d7d2c7; }
  table { width: 100%; border-collapse: collapse; margin: 18px 0; font-size: 15px; }
  th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--rule); vertical-align: top; }
  th { font-family: var(--data); font-size: 11px; font-weight: 500; color: var(--dim); text-transform: uppercase; letter-spacing: .06em; }
  tbody tr:hover { background: rgba(242, 238, 228, .04); }
  footer { border-top: 1px solid var(--rule); padding: 22px 0 40px; display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; font-family: var(--data); font-size: 11.5px; color: var(--dim); }
  footer a { text-decoration: none; border-bottom: 1px solid var(--rule); }
  footer a:hover { color: var(--signal); }
  @media (max-width: 720px) {
    nav.toc ol { grid-template-columns: 1fr; }
    table { font-size: 14px; }
    th, td { padding: 8px 8px; }
  }
</style>
</head>
<body>
<header>
  <div class="wrap bar">
    <a href="../index.html">← портфолио</a>
    <span>инструкция · бот и радар</span>
  </div>
</header>

<div class="wrap head">
  <h1>Инструкция: как этим пользоваться</h1>
  <p class="lead">Бот, радар заказов, портфолио и генераторы. От первого запуска до ежедневных действий.</p>
  <nav class="toc" aria-label="Содержание">
    <b>Содержание</b>
    <ol>{toc}</ol>
  </nav>
</div>

<main class="wrap">
{body}
</main>

<footer class="wrap">
  <span>Владимир Анисимов · Красноярск</span>
  <span><a href="../index.html">портфолио</a> · <a href="https://t.me/Helping19_bot">бот</a></span>
</footer>
</body>
</html>
"""


def main() -> None:
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    # заголовок и лид уже есть в шаблоне страницы
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and lines[0].strip() and not lines[0].startswith(("#", "|", "- ", "```")):
        lines.pop(0)
    body, toc = convert("\n".join(lines))
    links = "".join(f'<li><a href="#{anchor}">{html.escape(text)}</a></li>' for anchor, text in toc)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(PAGE.replace("{body}", body).replace("{toc}", links), encoding="utf-8")
    print(f"собрано: {TARGET.relative_to(ROOT)} · разделов {len(toc)}")


if __name__ == "__main__":
    main()
