"""Generate identical standalone and packaged policy pages from the reviewable Markdown."""

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "companion-site"


def render():
    paragraphs = []
    for paragraph in (
        (ROOT / "docs/extension/privacy.md").read_text().strip().split("\n\n")
    ):
        tag = (
            "h2"
            if paragraph.startswith("## ")
            else "h1"
            if paragraph.startswith("# ")
            else "p"
        )
        body = html.escape(paragraph.lstrip("# "))
        body = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", body)
        body = re.sub(
            r"\[(.*?)\]\((https://github\.com/[^)]+)\)",
            r'<a rel="noreferrer" href="\2">\1</a>',
            body,
        )
        paragraphs.append(f"<{tag}>{body}</{tag}>")
    page = (
        """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Privacy · LabelForge Companion</title>
<style>body{max-width:680px;margin:6vh auto;padding:0 22px 60px;font:17px/1.65 system-ui;color:#20252b}h1{border-top:6px solid #fa6737;padding-top:20px;line-height:1.15}h2{margin:34px 0 0}a{color:#96310e}</style>
<main>"""
        + "\n".join(paragraphs)
        + "</main></html>\n"
    )
    SITE.mkdir(exist_ok=True)
    for target in (SITE, ROOT / "extension"):
        (target / "privacy.html").write_text(page)


if __name__ == "__main__":
    render()
