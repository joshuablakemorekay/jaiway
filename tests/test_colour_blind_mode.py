"""Learning Support's "Colour-blind friendly colours" option.

The quizzes mark right answers green and wrong ones red, the pair that
red-green colour blindness can't separate. The option swaps them for blue and
orange. These tests check the toggle is wired end to end (panel checkbox,
the before-paint script, base.js), that the swapped colours stay readable,
and that every quiz selector the CSS recolours still exists, so renaming a
class on a quiz page can't quietly switch the feature off for that page.
"""
import pathlib
import re
from pathlib import Path

import pytest

from app import app

ROOT = Path(__file__).resolve().parent.parent
BASE_CSS = (ROOT / "static/css/base.css").read_text(encoding="utf-8")
BASE_JS = (ROOT / "static/js/base.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def home():
    return app.test_client().get("/").get_data(as_text=True)


def test_the_panel_offers_the_option(home):
    assert 'id="rs-colour"' in home
    assert "Colour-blind friendly colours" in home


def test_a_saved_choice_applies_before_the_page_paints(home):
    """Without this the quiz would flash green/red on every page load.

    The early script is a file now (inline scripts were moved out for the
    Content-Security-Policy). It still has to load in the <head>, before the
    body paints, so check where the page loads it as well as what it does."""
    head = home.split("</head>")[0]
    assert "js/pages/reading-support-early.js" in head
    early = (pathlib.Path(__file__).resolve().parent.parent
             / "static" / "js" / "pages" / "reading-support-early.js").read_text(encoding="utf-8")
    assert "if (s.colour)  el.classList.add('rs-colour');" in early


def test_base_js_saves_and_resets_the_option():
    options = re.search(r"var OPTIONS = \[([^\]]*)\]", BASE_JS).group(1)
    assert "'colour'" in options


def test_the_help_page_explains_it():
    page = app.test_client().get("/instructions").get_data(as_text=True)
    assert "Colour-blind friendly colours" in page


# ── Contrast ──────────────────────────────────────────────────────────────

def _luminance(hex_colour):
    raw = hex_colour.lstrip("#")
    channels = [int(raw[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
              for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a, b):
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _palette():
    block = re.search(r"html\.rs-colour \{([^}]*)\}", BASE_CSS).group(1)
    return dict(re.findall(r"--(cb-[a-z-]+):\s*(#[0-9A-Fa-f]{6})", block))


@pytest.mark.parametrize("ink", ["cb-good", "cb-bad"])
@pytest.mark.parametrize("paper", ["#FFFFFF", "cb-good-bg", "cb-bad-bg"])
def test_the_swapped_colours_pass_aa(ink, paper):
    """They are used as text on pale tints and as backgrounds for white text."""
    colours = _palette()
    paper_hex = colours.get(paper, paper)
    ratio = _contrast(colours[ink], paper_hex)
    assert ratio >= 4.5, f"{ink} on {paper} is {ratio:.2f}:1, below AA"


# ── Coverage ──────────────────────────────────────────────────────────────

# Each class the colour-blind CSS targets, and the file that defines it.
QUIZ_SELECTORS = {
    ".abc-option.is-correct": "static/css/alphabet.css",
    ".abc-option.is-wrong": "static/css/alphabet.css",
    ".abc-feedback.is-correct": "static/css/alphabet.css",
    ".abc-feedback.is-wrong": "static/css/alphabet.css",
    ".abc-result-verdict.is-pass": "static/css/alphabet.css",
    ".abc-result-verdict.is-fail": "static/css/alphabet.css",
    ".opt-btn.correct": "templates/tones_classes.html",
    ".opt-btn.wrong": "templates/tones_classes.html",
    ".listen-option.is-right": "templates/sentences.html",
    ".listen-option.is-wrong": "templates/sentences.html",
    ".sb-result.right": "templates/sentences.html",
    ".sb-result.wrong": "templates/sentences.html",
    ".qa-yes .qa-label": "templates/sentences.html",
    ".qa-no .qa-label": "templates/sentences.html",
    ".pron-heard.is-right": "templates/exercise.html",
    "#quizContent": "templates/exercise.html",
}


@pytest.mark.parametrize("selector, source", QUIZ_SELECTORS.items())
def test_every_recoloured_selector_is_still_real(selector, source):
    assert f"html.rs-colour {selector}" in BASE_CSS, f"{selector} not recoloured"
    text = (ROOT / source).read_text(encoding="utf-8")
    if selector.startswith("#"):
        assert f'id="{selector[1:]}"' in text, f"{selector} gone from {source}"
    else:
        assert selector in text, f"{selector} gone from {source}"


def _lab(hex_colour, sim=None):
    """CIELAB of a colour, optionally as seen with colour blindness
    (Machado 2009 simulation matrices)."""
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    rgb = [lin(int(hex_colour[i:i + 2], 16) / 255) for i in (1, 3, 5)]
    if sim:
        rgb = [max(0, min(1, sum(sim[i][j] * rgb[j] for j in range(3)))) for i in range(3)]
    r, g, b = rgb
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116  # noqa: E731
    return (116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z)))


DEUTERANOPIA = [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413],
                [-0.011820, 0.042940, 0.968881]]
PROTANOPIA = [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216],
              [-0.003882, -0.048116, 1.051998]]


@pytest.mark.parametrize("a, b", [("pali_roman", "paiboon"), ("pali_roman", "thai"),
                                  ("paiboon", "thai"), ("paiboon", "english"),
                                  ("thai", "english"), ("pali_roman", "english")])
def test_chanting_layers_stay_apart_with_colour_blindness(a, b):
    """The chanting book has no colour-blind switch (a printed copy cannot
    have one), so its Latin-script and meaning layers must stay clearly
    different for everyone. Green JaiScript and clay Pali once scored 8."""
    import math
    import chanting
    colours = {l["key"]: l["colour"] for l in chanting.CHANT_LAYERS}
    for sim in (None, DEUTERANOPIA, PROTANOPIA):
        gap = math.dist(_lab(colours[a], sim), _lab(colours[b], sim))
        assert gap >= 20, f"{a} and {b} only {gap:.0f} apart"


def test_calendar_christian_marks_change_shape():
    """Purple and blue dots are too alike to rely on, so shape does the work."""
    text = (ROOT / "templates/calendar.html").read_text(encoding="utf-8")
    assert "html.rs-colour .dot-christian { background: transparent;" in text
    assert "html.rs-colour .cal-grid .cal-ev.cat-christian,\n" in text
    assert "html.rs-colour .cal-legend .cat-christian::before { background: transparent;" in text


def test_phone_bars_use_strong_colours_for_everyone():
    """The pale tints scored 8.1 apart even with normal colour vision."""
    text = (ROOT / "templates/calendar.html").read_text(encoding="utf-8")
    phone = text.split("Phones, for everyone")[1]
    for rule in (".cal-grid .cal-ev.cat-buddhist { background: #E08A00; }",
                 ".cal-grid .cal-ev.cat-christian { background: #2E7DB5; }"):
        assert "        " + rule in phone


def test_listening_answers_show_a_tick_or_cross():
    """These were the one quiz that marked answers by colour alone."""
    text = (ROOT / "templates/sentences.html").read_text(encoding="utf-8")
    assert '.listen-option.is-right::after { content: " ✓"' in text
    assert '.listen-option.is-wrong::after { content: " ✗"' in text
