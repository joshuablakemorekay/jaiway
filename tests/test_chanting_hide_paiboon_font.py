"""Switching off the chanting book's Paiboon layer must not restyle the book.

The layer toggle puts `hide-paiboon` on the whole #chant-book wrapper. The
site-wide romanisation rule in base.css matches any class *containing*
"paiboon", so without an exclusion every word in the book turned into
spaced-out monospace on devices where the layer was off (found on a phone,
2026-12-17).
"""
import re
from pathlib import Path

BASE_CSS = Path(__file__).resolve().parent.parent / "static" / "css" / "base.css"


def test_romanisation_rule_skips_the_hidden_layer_wrapper():
    css = BASE_CSS.read_text(encoding="utf-8")
    selectors = re.findall(r'\[class\*="paiboon"\][^,{]*', css)
    assert selectors, "romanisation rule not found in base.css"
    for sel in selectors:
        assert ":not(.hide-paiboon)" in sel, (
            f"{sel!r} also matches the chanting book's hide-paiboon wrapper")


def test_layer_toggle_still_uses_hide_prefix():
    # If the toggle's class name changes, the exclusion above must change too.
    js = (BASE_CSS.parent.parent / "js" / "pages" / "chanting-layers.js").read_text(encoding="utf-8")
    assert "'hide-' + box.dataset.layer" in js
