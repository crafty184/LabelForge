"""Generate identical standalone and packaged legal pages from the reviewable Markdown."""

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGETS = (ROOT / "companion-site", ROOT / "extension")
PAGES = {
    "privacy.html": ("Privacy", "docs/extension/privacy.md"),
    "terms.html": ("Terms", "docs/terms.md"),
}


def inline(text):
    body = html.escape(text)
    body = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", body)
    return re.sub(
        r"\[(.*?)\]\((https://[^)]+)\)", r'<a rel="noreferrer" href="\2">\1</a>', body
    )


def page(title, source):
    blocks = []
    for block in (ROOT / source).read_text().strip().split("\n\n"):
        if block.startswith("- "):
            items = "".join(f"<li>{inline(x[2:])}</li>" for x in block.splitlines())
            blocks.append(f"<ul>{items}</ul>")
            continue
        level = len(block) - len(block.lstrip("#"))
        tag = f"h{level}" if level else "p"
        blocks.append(f"<{tag}>{inline(block.lstrip('# '))}</{tag}>")
    return (
        """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>"""
        + title
        + """ · LabelForge</title>
<style>body{max-width:680px;margin:6vh auto;padding:0 22px 60px;font:17px/1.65 system-ui;color:#20252b}h1{border-top:6px solid #fa6737;padding-top:20px;line-height:1.15}h2{margin:34px 0 0}a{color:#96310e}</style>
<main>"""
        + "\n".join(blocks)
        + "</main></html>\n"
    )


def render():
    for name, (title, source) in PAGES.items():
        for target in TARGETS:
            target.mkdir(exist_ok=True)
            (target / name).write_text(page(title, source))


def check():
    for name, (title, source) in PAGES.items():
        for target in TARGETS:
            if (target / name).read_text() != page(title, source):
                raise ValueError("Regenerate legal pages using tools/companion/site.py")


if __name__ == "__main__":
    render()
