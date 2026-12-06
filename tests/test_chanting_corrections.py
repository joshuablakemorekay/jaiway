"""The reviewed corrections (chanting_corrections.py) and the printed copy."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DATABASE_URL', '')

import chanting  # noqa: E402
from chanting_corrections import CORRECTIONS, apply_corrections  # noqa: E402


def _target(chants, entry):
    chant = next(c for c in chants if c['id'] == entry['chant'])
    if entry['verse'] is None:
        return chant
    return next(v for v in chant['verses'] if v['number'] == entry['verse'])


@pytest.mark.parametrize('entry', CORRECTIONS,
                         ids=[f"{e['item']}-{e['chant']}-{e['verse']}" for e in CORRECTIONS])
def test_each_correction_is_in_the_app_and_the_print_is_kept(entry):
    corrected = _target(chanting.CHANTS, entry)
    printed = _target(chanting.PRINTED_CHANTS, entry)
    for layer, old, new in entry['edits']:
        assert new in corrected[layer]
        assert old in printed[layer]
    assert any(c['item'] == entry['item'] for c in corrected['corrections'])
    assert 'corrections' not in printed


def test_a_correction_that_does_not_match_stops_loading():
    chants = [{'id': 'x', 'verses': [{'number': 1, 'pali': 'abc'}]}]
    bad = [{'item': 0, 'chant': 'x', 'verse': 1, 'edits': [('pali', 'zzz', 'y')]}]
    with pytest.raises(ValueError):
        apply_corrections(chants, bad)


def test_a_partial_record_skips_what_it_does_not_hold():
    chants = [{'id': 'x', 'verses': [{'number': 1, 'pali': 'abc'}]}]
    entries = [{'item': 0, 'chant': 'x', 'verse': 1, 'edits': [('pali', 'b', 'B')]},
               {'item': 0, 'chant': 'x', 'verse': 2, 'edits': [('pali', 'b', 'B')]},
               {'item': 0, 'chant': 'y', 'verse': 1, 'edits': [('pali', 'b', 'B')]}]
    apply_corrections(chants, entries, strict=False)
    assert chants[0]['verses'][0]['pali'] == 'aBc'


def test_the_note_shows_on_the_page():
    import app as flaskapp
    client = flaskapp.app.test_client()
    page = chanting.CHANTS[[c['id'] for c in chanting.CHANTS].index('bot-khat-sikkhabot-10')]
    n = page.get('page_start')
    html = client.get(f'/chanting/page/{n}').data.decode('utf-8')
    assert 'มะหาการุณิโก มุนี,' in html
    assert 'the temple book prints' in html
