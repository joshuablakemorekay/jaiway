"""Phone spacing: the things that made pages hard to read on a small screen.

Found on a phone, 2026-12-30: justified text stretched into wide gaps, section
titles squashed into a tall stack, and columns wider than the card they sat in.
The shared fixes live in one block at the end of base.css.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
SCREEN_TEMPLATES = [p for p in TEMPLATES.rglob("*.html") if "print" not in p.parts]
BASE_CSS = (ROOT / "static/css/base.css").read_text(encoding="utf-8")


def test_justified_pages_line_up_left_on_phones():
    for path in SCREEN_TEMPLATES:
        html = path.read_text(encoding="utf-8")
        if not re.search(r"text-align:\s*justify", html):
            continue
        phone_css = "".join(re.split(r"@media \(max-width: \d+px\)", html)[1:])
        assert "text-align: left" in phone_css, (
            f"{path.name} justifies its text but never undoes it on phones")


def test_no_column_is_forced_wider_than_a_phone_card():
    sheets = SCREEN_TEMPLATES + list((ROOT / "static/css").glob("*.css"))
    for path in sheets:
        wide = re.findall(r"minmax\((?:2[89]\d|[3-9]\d\d)px", path.read_text(encoding="utf-8"))
        assert not wide, f"{path.name}: use minmax(min(300px, 100%), 1fr), not {wide}"


def test_shared_phone_block_is_present():
    block = BASE_CSS.split("PHONE SPACING", 1)[1]
    assert "@media (max-width: 600px)" in block
    assert ".section-header::after" in block


@pytest.mark.parametrize("url,left_out", [
    ("/chanting", True), ("/chanting/contents", True), ("/chanting/page/20", True),
    ("/bob-writings", False), ("/theravada", False),
])
def test_only_the_chanting_book_keeps_its_own_spacing(make_client, url, left_out):
    html = make_client().get(url).get_data(as_text=True)
    main_tag = re.search(r"<main[^>]*>", html).group(0)
    assert ("own-spacing" in main_tag) is left_out


def test_purple_section_bars_keep_their_white_titles():
    # An inline colour beat the bar's white and left dark text on purple.
    for path in SCREEN_TEMPLATES:
        html = path.read_text(encoding="utf-8")
        for style in re.findall(r'<div class="section-header"[^>]*>\s*<h[23][^>]*style="([^"]*)"', html):
            assert not re.search(r"(^|;)\s*color:", style), f"{path.name}: {style}"
