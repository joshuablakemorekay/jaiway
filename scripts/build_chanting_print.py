"""Build the Digital Chanting Book as one print-ready A4 PDF.

    python scripts/build_chanting_print.py            # proof copy
    python scripts/build_chanting_print.py --final    # no "proof" stamp
    python scripts/build_chanting_print.py --volumes  # the three-volume edition
    python scripts/build_chanting_print.py --colour two   # black + red headings
    python scripts/build_chanting_print.py --colour full  # the app's colours

COLOUR (2026-11-17): so Josh can compare print prices, `--colour two` prints
headings in red (two-ink printing, the photo goes grey) and `--colour full`
uses the app's purple, red and saffron with the photo in colour. Only colours
change, never sizes, so the pages break exactly as the black-and-white book.
The file name gets -two-colour / -full-colour on the end.

THREE VOLUMES (2026-11-12): Pra Kru Bob asked for the book in three volumes
with an index of every chant. `--volumes` prints the same chants, in the
same order, as _print/chanting-volume-1/2/3.pdf, following the plan in
chanting_volumes.py — which Part goes in which volume is one number there,
so the abbot's decision is a one-line change. Both editions carry the
occasion guide, the day-of-the-week chants, the reflections (Part 17)
(chanting_reflections.py) and the indexes.

Every chant in book order, with all five layers and a short commentary, laid
out by templates/print/chanting_book_print.html and turned into a PDF by the
copy of Chrome already on this machine (headless, so no window opens).
Nothing new to install: Chrome shapes Thai properly, which ReportLab does
not — its stacked vowels and tone marks land in the wrong place.

ONE A4 volume. The first layout was A5, which ran to over 1,100 pages and
needed three volumes — too many, and too expensive to print. A4 with the
verses in two columns holds the whole book in one.

The commentary is the short version from chanting_print_short.py; the app
keeps the full text. A chant with no short version yet is printed with its
full text, and the script says how many those are.

The contents page needs to know which PDF page each chant lands on, and that
is only known once the PDF exists. So the book is rendered TWICE: pass one
with placeholder numbers, then PyMuPDF finds each chant's invisible locator
text, then pass two with the real numbers. The page-number column is a fixed
width in the CSS, so both passes paginate identically — and the script
checks that rather than trusting it.

Reads only chanting.py and chanting_print_short.py. It never imports app, so
it never touches the live database.
"""
import argparse
import collections
import datetime
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup, escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import chanting  # noqa: E402
from chanting_print_short import SHORT  # noqa: E402
from chanting_owen import OWEN_BOOK, OWEN_CHANTS, OWEN_GLOSSARY  # noqa: E402
from chanting_reflections import (  # noqa: E402
    REFLECTION_CHANTS, PART_TITLE as REFLECTIONS_PART_TITLE)
from chanting_volumes import (  # noqa: E402
    REFLECTIONS_VOLUME, CHANT_VOLUME, DAILY_ORDER, DAY_CHANTS, OCCASIONS, OWEN_VOLUME,
    PART_VOLUME, SPLITS, VOLUMES)

CHROME_PATHS = [
    r'C:\Program Files\Google\Chrome\Application\chrome.exe',
    r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
    r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
]

# Chants with no book page cannot be placed, and go at the end under a
# heading that says so rather than being guessed into a part.
UNPLACED = {'title': '', 'title_english': 'Chants not yet placed on a page of the book'}

# The app's own JaiScript font, so paper and screen draw the
# spelling from one file. See scripts/fetch_spelling_font.py for why the
# spelling has a font of its own.
SPELLING_FONT = os.path.join(ROOT, 'static', 'fonts', 'thaibridge-spelling.woff2')
# Fixed (non-variable) copies of the book's other fonts, SIL Open Font
# Licence (OFL-*.txt beside them). Kept out of static/ so the app never serves them.
PRINT_FONTS = os.path.join(ROOT, 'scripts', 'print_fonts')

# Chants that ended with a line or two alone on a page before a new Part
# (found 2026-11-17: pp. 57, 108, 675, 740 of the 756-page book. Part 4
# is a single 1.2-page chant, and Owen's Lakkhana Sutta (p. 701) is dense prose
# that still spilled 5 lines when closed up, so those two are left as they are).
# They are set with slightly closer verses so they end a page sooner. If the
# text changes, re-check the last page of each Part and update this list.
TIGHT_CHANTS = {
    'kham-kho-khama-phra-rattanatrai', 'mahacunda-bojjhanga-suttam',
    'reflection-striving',
}


def locator(chant_id):
    return f'LOC[{chant_id}]'


def find_chrome():
    for path in CHROME_PATHS:
        if os.path.exists(path):
            return path
    found = shutil.which('chrome') or shutil.which('msedge')
    if found:
        return found
    sys.exit('Could not find Chrome or Edge to print the PDF with.')


def page_material():
    """The book's own page text (PAGE_BLOCKS), tied to the chants around it.

    Added 2026-12-06 (review question 12): the print edition used to leave
    this out, so printed headings, instructions, service closings and
    footnotes were in the app but missing from the PDF.

    The app shows the book page by page; this edition goes chant by chant. So
    each run of blocks is attached to a chant, by where it sits in the book:

      * inside a chant (the chant runs on past it): just before the first
        line of the next page, which is where the book prints it — usually
        a page's footnotes, or a heading partway through a long sutta;
      * between two chants: headings go BEFORE the chant that starts next,
        and everything else AFTER the chant it follows, so a service closing
        never drifts to the top of the next Part;
      * before the first chant or after the last: whichever chant is there.

    Two kinds are left out because the edition already prints them: an
    invitation block that names its chant (it prints under that chant's
    title) and a heading that is a Part title (it prints as the Part heading).

    Returns {chant id: {'before': [...], 'after': [...],
                        'before_verse': {verse number: [...]}}}.
    """
    part_titles = {e['title'] for e in chanting.CONTENTS if e.get('level') == 'section'}
    pages, _ = chanting.build_page_index()
    seq = [entry for page in pages for entry in page['entries']]
    out = collections.defaultdict(
        lambda: {'before': [], 'after': [], 'before_verse': collections.defaultdict(list)})

    for i, entry in enumerate(seq):
        # A line printed between a chant's title and its first verse.
        if entry.get('under_title'):
            out[entry['chant']['id']]['before'].extend(entry['under_title'])
        if entry.get('kind') != 'blocks':
            continue
        blocks = [b for b in entry['blocks']
                  if not (b.get('type') == 'invitation' and b.get('chant'))
                  and not (b.get('type') == 'heading' and b.get('thai') in part_titles)]
        if not blocks:
            continue
        prev = next((e for e in reversed(seq[:i]) if e.get('kind') != 'blocks'), None)
        nxt = next((e for e in seq[i + 1:] if e.get('kind') != 'blocks'), None)

        if prev and nxt and prev['chant']['id'] == nxt['chant']['id'] and nxt['verses']:
            out[nxt['chant']['id']]['before_verse'][nxt['verses'][0]['number']].extend(blocks)
            continue
        for block in blocks:
            # A title's flourish stays with the heading it sits under.
            heads = block.get('type') == 'heading' or (
                block.get('type') == 'divider' and block.get('style') == 'flourish')
            if nxt and (heads or prev is None):
                out[nxt['chant']['id']]['before'].append(block)
            else:
                out[prev['chant']['id']]['after'].append(block)
    return out


PAGE_MATERIAL = page_material()


# ── Scripture references in plain English (Josh, 2026-12-06) ──
# The book's footnotes cite the Thai Tipiṭaka in Thai shorthand, e.g.
# "อภิ.ยม. 38/1": volume 38, section (ข้อ) 1 — the number after the slash is a
# section, not a page. The Thai stays exactly as printed; the print edition
# adds one English line under it so an English reader can tell what it is.
# Only a reference that is read in full gets a line: anything unrecognised
# is left alone rather than guessed at.
_THAI_DIGITS = str.maketrans('๐๑๒๓๔๕๖๗๘๙', '0123456789')
_AN = 'Aṅguttara Nikāya, Book of '
_CITE_BOOKS = {
    'วิจู': 'Vinaya, Cullavagga',
    'ทีสี': 'Dīgha Nikāya, Sīlakkhandhavagga',
    'ทีมหา': 'Dīgha Nikāya, Mahāvagga',
    'ทีปา': 'Dīgha Nikāya, Pāṭikavagga',
    'มมู': 'Majjhima Nikāya, Mūlapaṇṇāsa',
    'มอุ': 'Majjhima Nikāya, Uparipaṇṇāsa',
    'สํส': 'Saṃyutta Nikāya, Sagāthavagga',
    'สํมหา': 'Saṃyutta Nikāya, Mahāvagga',
    'ขุขุ': 'Khuddaka Nikāya, Khuddakapāṭha',
    'ขุธ': 'Khuddaka Nikāya, Dhammapada',
    'ขุอุ': 'Khuddaka Nikāya, Udāna',
    'ขุสุ': 'Khuddaka Nikāya, Sutta Nipāta',
    'อภิสํ': 'Abhidhamma, Dhammasaṅgaṇī',
    'อภิปุ': 'Abhidhamma, Puggalapaññatti',
    'อภิยม': 'Abhidhamma, Yamaka',
    'อภิป': 'Abhidhamma, Paṭṭhāna',
}
for _prefix in ('อํ', 'องฺ', 'อง'):
    for _thai, _book in (('ทุก', 'Twos'), ('ติก', 'Threes'), ('จตุกก', 'Fours'),
                         ('จตุกฺก', 'Fours'), ('ปญฺจก', 'Fives'), ('ฉกฺก', 'Sixes'),
                         ('อฏฐก', 'Eights'), ('อฏฺฐก', 'Eights'), ('ทสก', 'Tens'),
                         ('เอกาทสก', 'Elevens')):
        _CITE_BOOKS[_prefix + _thai] = _AN + _book
_CITE_REF = re.compile(r'([฀-๿][฀-๿.\s]*?)\s*(\d+)/([\d\-]+)')


# Page 41 (review question 6): the book prints its footnotes 1 and 2 shifted
# by one volume — the Kathāvatthu is cited as the Yamaka (38) and the Yamaka
# as the Paṭṭhāna (40); footnote 3, on the Mahāpaṭṭhāna, is right. Josh kept
# the Thai exactly as printed; the English line says what is printed and
# names the text the passage really opens (Josh, 2026-12-06). Keyed by the
# printed reference (as in SUTTACENTRAL) and the footnote's own number.
CITE_NOTES = {
    ('อภิยม38/1', '1'): (
        'Source as printed: Thai Tipiṭaka, Abhidhamma, Yamaka, volume 38, section 1. '
        'The passage above is the opening of the Kathāvatthu, which is volume 37.',
        ['kv1.1']),
    ('อภิป40/1', '2'): (
        'Source as printed: Thai Tipiṭaka, Abhidhamma, Paṭṭhāna, volume 40, section 1. '
        'The passage above is the opening of the Yamaka, which is volumes 38–39.',
        []),
    ('อภิป40/1', '3'): (None, ['patthana1.1']),
}


def _cite_key(thai):
    return re.sub(r'[\s.,]', '', (thai or '').translate(_THAI_DIGITS))


def cite_english(thai, marker=None):
    note = CITE_NOTES.get((_cite_key(thai), str(marker)))
    if note and note[0]:
        return note[0]
    return _cite_english(thai)


def _cite_english(thai):
    """'อภิ.ยม. 38/1' -> 'Source in the Thai Tipiṭaka: Abhidhamma, Yamaka,
    volume 38, section 1.' Empty when any part is not recognised."""
    text = (thai or '').translate(_THAI_DIGITS).strip().rstrip(',.')
    if len(text) > 80:  # a sentence of Thai, not a bare reference
        return ''
    based_on = text.startswith('นัย')
    if based_on:
        text = text[len('นัย'):].strip()
    parts, at = [], 0
    for m in _CITE_REF.finditer(text):
        if text[at:m.start()].strip(' ,.'):
            return ''
        abbr = re.sub(r'[\s.]', '', m.group(1))
        vol, sec = int(m.group(2)), m.group(3)
        if abbr == 'วิมหา':
            book = {1: 'Mahāvibhaṅga', 2: 'Mahāvibhaṅga', 4: 'Mahāvagga', 5: 'Mahāvagga'}.get(vol)
            book = book and 'Vinaya, ' + book
        else:
            book = _CITE_BOOKS.get(abbr)
        if not book:
            return ''
        parts.append(f"{book}, volume {vol}, section{'s' if '-' in sec else ''} {sec}")
        at = m.end()
    if not parts or text[at:].strip(' ,.'):
        return ''
    lead = 'Based on the Thai Tipiṭaka: ' if based_on else 'Source in the Thai Tipiṭaka: '
    return lead + '; '.join(parts) + '.'


# Where an English reader can read the same text free: SuttaCentral
# (Josh, 2026-12-06). The Thai Tipiṭaka's volume and section numbers do not
# carry over to SuttaCentral's own numbering, so each reference was matched by
# hand to the text the chant is, and every page was checked on SuttaCentral
# to exist and to have an English translation. A reference that could not be
# matched with confidence (page 27's, whose verses SuttaCentral does not
# hold, and page 38's first, which names a Saṃyutta reference for words that
# are the Vinaya's) — or whose text has no English
# there (the Yamaka, the Puggalapaññatti) — has no link, and the three Abhidhamma references on
# the book's page 41 have none because they look shifted by one volume
# (review question 6). Keys are the printed reference with spaces, dots and
# commas taken out and Thai digits made Arabic.
SUTTACENTRAL = {
    'องฺเอกาทสก24/370-371': ['an11.15'],
    'นัยมมู12/17-8': ['mn2'],
    'วิจู7/87-88-121-2': ['pli-tv-kd16'],
    'ขุขุ25/3ขุสุ25/376': ['kp5', 'snp2.4'],
    'ขุขุ25/5ขุสุ25/367': ['kp6', 'snp2.1'],
    'ขุขุ25/13ขุสุ25/353': ['kp9', 'snp1.8'],
    'วิจู7/11-12อํจตุกก21/94-95': ['pli-tv-kd15', 'an4.67'],
    'สํส15/320-223': ['sn11.3'],
    'อํทสก24/25-6-7': ['an10.17'],
    'อํปญฺจก22/81-2-3': ['an5.57'],
    'สํมหา19/10-12': ['sn45.8'],
    'ขุธ25/51': ['dhp273-289'],
    'อํทุก20/73-74': ['an2.11-20'],
    'อํจตุกฺก21/44': ['an4.34'],
    'ทีมหา10/324มมู12/303': ['dn22', 'mn10'],
    'ขุขุ25/1-2': ['kp1', 'kp2'],
    'วิมหา2/531-542': ['pli-tv-bu-vb-sk'],
    'วิมหา2/558-570': ['pli-tv-bu-vb-sk'],
    'วิมหา5/92ทีมหา10/105': ['pli-tv-kd6', 'dn16'],
    'ขุอุ25/73-4วิมหา4/1': ['ud1.1', 'pli-tv-kd1'],
    'ขุอุ25/74-5-6วิมหา4/2-3-4': ['ud1.1', 'pli-tv-kd1'],
    'ทีปา11/209': ['dn32'],
    'วิมหา1/1': ['pli-tv-bu-vb-pj1'],
    'ทีสี9/1': ['dn1'],
    'อภิสํ34/1-2': ['ds1.1'],
    'วิมหา4/170': ['pli-tv-kd1'],
    'วิมหา4/171': ['pli-tv-kd1'],
    'วิมหา4/17-23': ['pli-tv-kd1'],
    'ทีมหา10/287': ['dn20'],
    'อํทสก24/115-120': ['an10.60'],
    'อํอฏฐก23/158-162': ['an8.6'],
    'สํส15/315-6': ['sn3.25'],
    # Matched from the page the footnote is printed on (2026-12-06), each
    # checked by finding the chant's own Pāli wording in SuttaCentral's text.
    'องทสก24/24-5': ['an10.48'],
    'ขุสุ25/360-361': ['snp1.10'],
    'สํส15/148': ['sn11.14'],
    'องฺจตุกฺก21/74องฺปญฺจก22/59': ['an4.52', 'an5.47'],
    'มอุ14/348': ['mn131'],
    'อํฉกฺก22/322': ['an6.12'],
    'อํทุก20/74-75': ['an2.11-20'],
    'อํติก20/368-9': ['an3.136'],
    # Page 28: footnote 1 closes the Tilakkhaṇādi verses (Dhp 277-279 and
    # 85-89); 2 and 3 mark the Khemākhema verses (Dhp 188-192) — placed from
    # the photograph of the page (IMG_0290), checked against SuttaCentral.
    'ขุขุ25/51': ['dhp273-289', 'dhp76-89'],
    'ขุธ25/26': ['dhp179-196'],
    'ขุธ25/40': ['dhp179-196'],
}


def cite_links(thai, marker=None):
    """'ขุ. ขุ. 25/3 ขุ. สุ. 25/376' -> 'Read it in English: suttacentral.net/kp5
    and suttacentral.net/snp2.4'. Empty for a reference with no match."""
    key = _cite_key(thai)
    note = CITE_NOTES.get((key, str(marker)))
    uids = note[1] if note else SUTTACENTRAL.get(key)
    if not uids:
        return ''
    return 'Read it in English: ' + ' and '.join(f'suttacentral.net/{u}' for u in uids)


def book_parts():
    """Every chant in book order, grouped under the book's own part headings.

    The part headings are the `section` rows of CONTENTS (ทำวัตรเช้า and the
    like), each with the book page it starts on. A chant belongs to the last
    part that starts at or before its own first page. Chants before the
    first part sit in a part with no heading; chants with no page at all
    get the UNPLACED heading.
    """
    sections = sorted(
        (e for e in chanting.CONTENTS
         if e.get('level') == 'section' and isinstance(e.get('page'), int)),
        key=lambda e: e['page'])
    parts = [{'heading': None, 'chants': []}]
    upcoming = list(sections)
    for chant in chanting.chants_in_book_order():
        page = chant.get('page_start')
        while upcoming and isinstance(page, int) and page >= upcoming[0]['page']:
            parts.append({'heading': upcoming.pop(0), 'chants': []})
        if not isinstance(page, int) and parts[-1]['heading'] is not UNPLACED:
            parts.append({'heading': UNPLACED, 'chants': []})
        parts[-1]['chants'].append(chant)
    return [p for p in parts if p['chants']]


def commentary(chant, key):
    """The paragraphs to print for one commentary section of one chant:
    the short version where there is one, otherwise the app's full text."""
    short = SHORT.get(chant['id'], {}).get(key)
    if short:
        return [short]
    return chant.get(key) or []


# The printed book writes a final ย as i (dûai, nɔ́ɔi, ləəi), where the app
# writes y (dûay, nɔ́ɔy, ləəy). Josh's choice for the book, 2026-11-06; its
# pronunciation guide explains both. Done here, at print time, so the data
# and the app keep one spelling. ai/aai never had a y, and a word with no
# tone mark or ɛ ɔ ə ʉ ŋ (English, Pali IAST) is never touched.
_TONES = '̀́̂̌'
_WORD = re.compile('[a-zA-ZɛɔəʉŋÀ-ɏḀ-ỿ̀-ͯ]+')
_FINAL_Y = re.compile('(u[%s]?a|ʉ[%s]?a|o[%s]?o?|ɔ[%s]?ɔ?|ə[%s]?ə?|u[%s]?)y$' % ((_TONES,) * 6))
_THAIISH = re.compile('[%sɛɔəʉŋ]' % _TONES)
_PLAIN_FINAL_Y = {'dooy', 'kuy', 'rooy', 'ooy'}


def book_spelling(text):
    """JaiScript as the printed book shows it: final ย as i."""
    if not text:
        return text

    def swap(m):
        word = unicodedata.normalize('NFD', m.group(0))
        if _FINAL_Y.search(word) and (_THAIISH.search(word) or word.lower() in _PLAIN_FINAL_Y):
            return m.group(0)[:-1] + 'i'
        return m.group(0)
    return _WORD.sub(swap, text)


# Verse layout: which lines are verse and where they split. Shared with the
# app's chant pages, so it lives in chanting_layout.py.
from chanting_layout import halves, is_verse_chant, verse_rows, verse_split  # noqa: E402,F401


# Thai script has no spaces inside a word, so the browser will break a Pali
# word anywhere, and did, mid-word and with no sign of it. Ordinary words are
# now kept whole. A word too long for a column may break only after a
# syllable ending in ะ or า, and shows a dash there (a soft hyphen).
_LONG_WORD = 30
_SYLLABLE_END = re.compile('([ะา])(?=[ก-ฮเแโใไ])')


def pali_words(text):
    if not text:
        return text
    out = []
    for word in text.split(' '):
        if len(word) <= _LONG_WORD:
            out.append('<span class="nw">%s</span>' % escape(word))
        else:
            out.append(_SYLLABLE_END.sub(lambda m: m.group(1) + '­', str(escape(word))))
    return Markup(' '.join(out))


def pali_marked(text, marks, first_half=None):
    """`pali_words`, with the book's raised footnote marks put back.

    A mark with `after` follows the word that ends that text; one without
    goes at the end of the line. For a line set as two halves, pass the
    other half as `first_half` when rendering the SECOND half: an `after`
    mark found in the first half is not repeated, and end marks only go on
    the second. Called with `first_half=False` for the first half.
    """
    if not text:
        return text
    if not marks:
        return pali_words(text)
    words = [str(pali_words(word)) for word in text.split(' ')]
    second = first_half not in (None, False)
    for item in marks:
        sup = '<sup class="fn-sup">%s</sup>' % escape(item['mark'])
        after = item.get('after')
        if after:
            if second and after in first_half:
                continue
            if after not in text:
                continue
            end = text.index(after) + len(after)
            words[text[:end].count(' ')] += sup
        elif first_half is None or second:
            words[-1] += sup
    return Markup(' '.join(words))


# ── Contents, organised like Ajarn Owen's and Ajarn Sujan's books ──
# (Josh, 2026-11-06.) The parts stay in the temple book's order, so monks
# chanting from its Thai text can follow; they are numbered and given short,
# plain English names, keyed by the book's own Thai heading.
PART_NAMES = {
    'ทำวัตรเช้า': 'Morning Chanting',
    'เสขิยวัตร': 'The 75 Training Rules (Sekhiya)',
    'พระสูตร ปาฐะ และคาถาที่กำหนดสวดในภาคเช้า': 'Morning Suttas and Verses',
    'สวดแจง': 'Suat Jaeng: the Canon in Summary',
    'พระอภิธรรมสังเขป': 'The Abhidhamma in Summary',
    'ทำวัตรเย็น': 'Evening Chanting',
    'พระสูตร พระปริตร ปาฐะ และคาถาที่กำหนดสวดในภาคเย็น': 'Evening Suttas and Protection Chants',
    'พระสูตร พระปริตร พระปาฐะที่กำหนดสวดในวันโกน วันพระ เวลาเย็น': 'The Observance Day and its Eve (Evening)',
    'พระสูตร พระปริตร พระปาฐะที่กำหนดสวดในวันขึ้นหรือแรม ๘ ค่ำ เวลาเย็น': 'The Eighth Day of the Moon (Evening)',
    'พระสูตรที่กำหนดสวดในวันขึ้น ๑๔ ค่ำ เวลาเย็น': 'The 14th Day of the Waxing Moon (Evening)',
    'พระสูตรที่กำหนดสวดในวันแรม ๗ ค่ำ เวลาเย็น': 'The 7th Day of the Waning Moon (Evening)',
    'พระสูตรที่กำหนดสวดในวันแรม ๑๓ ค่ำหรือ ๑๔ ค่ำ เวลาเย็น': 'The 13th or 14th Day of the Waning Moon (Evening)',
    'บทสวดมนต์ ทำวัตรเช้า-เย็น แปล': 'Morning and Evening Chanting, with Thai Translation',
    'ภาคปกิณกะ': 'Miscellaneous Chants and Formal Requests',
    'ภาคผนวก': 'Appendix: Ceremonies and Procedures',
    '': 'Other Chants',            # chants with no page in the temple book
}


def number_parts(parts):
    """Give each headed part its number and short name, in book order."""
    n = 0
    for part in parts:
        h = part['heading']
        if not h:
            continue
        n += 1
        part['number'] = n
        part['name'] = PART_NAMES.get(h.get('title'), h.get('title_english'))
    return parts


# ── One book or three volumes (Pra Kru Bob's request, 2026-11-12) ──
# The same chants, the same order, the same template. A "book" below is
# either the whole one-volume edition or one of the three volumes; the plan
# for which Part goes in which volume is chanting_volumes.py.

# The printed books' own title (Josh, 2026-11-12). chanting.BOOK keeps the
# temple book's title, which the app shows; only paper and covers use this.
PRINT_TITLE = {
    'over': 'Wat Mahathat',
    'title': 'Universal Pāli Chanting Book',
    'edition': 'Purple & Gold Edition',
    'subtitle': 'A Five-Layer Guide to Theravāda Buddhist Chanting',
    'study': 'United Kingdom Study edition — with romanisation, translation and commentary',
}

# A full-page photograph before the Morning Service (Josh, 2026-11-12).
# Kept OUTSIDE the repository, in the chanting book's OneDrive folder, like
# the cover emblem; with no file the book prints without the page.
# It sits in the folder itself, NOT in Photos: since 2026-12-05 Photos holds
# exactly the collage's photos, and build_chanting_collage.py uses them all.
BOOK_FOLDER = os.path.join(os.path.expanduser('~'), 'OneDrive', 'Documents', 'Documents', 'SMOALD',
                           'Jaiway', 'Digital Chanting Book')
PHOTO = os.path.join(BOOK_FOLDER, 'Parivasa at Wat Buddhapadipa 2026-07-10.png')
PHOTO_CAPTION = 'Parivāsa at Wat Buddhapadipa, Wimbledon, 10 July 2026'

# The two-page photo collage straight after the last chant (Josh, 2026-12-05),
# made by build_chanting_collage.py. With no files the book prints without it.
COLLAGE = {side: os.path.join(BOOK_FOLDER, 'Collage', f'collage-{side}.jpg')
           for side in ('left', 'right')}

# The portraits on the monks page before the collage (Josh, 2026-12-06),
# cropped to one size by build_monk_portraits.py. A missing one is left out.
MONK_PORTRAITS = os.path.join(BOOK_FOLDER, 'Monks')
MONK_KEYS = ('laow', 'robert', 'wichet', 'apichat', 'joshua')


def file_url(path):
    return 'file:///' + path.replace(os.sep, '/')

# Locators for the guide sections, so the contents can give their pages.
GUIDE_IDS = ('guide-occasions', 'guide-days', 'index-chants', 'index-first-lines')


def split_into_volumes(parts):
    """Each numbered part cut into runs by volume, in book order.

    Returns {volume number: [part, ...]}, where a part that is split keeps
    its number and name and is marked `continued` in every volume after the
    one it starts in."""
    out = {v['number']: [] for v in VOLUMES}
    for part in parts:
        volume = PART_VOLUME[part.get('number') or 16]
        pieces = []
        for chant in part['chants']:
            volume = SPLITS.get(chant['id'], volume)
            home = CHANT_VOLUME.get(chant['id'], volume)
            if not pieces or pieces[-1]['volume'] != home:
                pieces.append({'volume': home, 'chants': []})
            pieces[-1]['chants'].append(chant)
        for i, piece in enumerate(pieces):
            out[piece['volume']].append(dict(part, chants=piece['chants'], continued=i > 0))
    return out


def _sort_key(text):
    """Alphabetical order that ignores accents, 'The' and quote marks."""
    text = unicodedata.normalize('NFD', text or '')
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r'^[\W_]+', '', text).lower()
    return re.sub(r'^(the|a|an) ', '', text)


def _first_line(text, limit=60):
    text = re.sub(r'\s+', ' ', (text or '').split('\n')[0]).strip().rstrip(',.;:')
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0] + ' …'


def index_entries(books):
    """Every chant of the edition, for the index of chants: label, the
    romanised title under it, and the book it is in."""
    entries = []
    for book in books:
        for part in book['parts']:
            for c in part['chants']:
                roman = c.get('title_pali') or c.get('title_roman') or ''
                label = c.get('title_english') or roman or c.get('title_thai')
                entries.append({'id': c['id'], 'label': label,
                                'roman': roman if roman != label else '',
                                'thai': c.get('title_thai', '')})
        for c in book['owen_chants'] + book['reflection_chants']:
            entries.append({'id': c['id'], 'label': c['title_english'],
                            'roman': c['title'], 'thai': c.get('title_thai', '')})
    return sorted(entries, key=lambda e: _sort_key(e['label']))


def first_line_entries(book):
    """This book's chants by the first line of their Pali. A chant with no romanised Pali (an order of service in
    Thai) has no first line to index."""
    lines = []
    for part in book['parts']:
        for c in part['chants']:
            first = next((v.get('pali_roman') for v in c['verses'] if v.get('pali_roman')), '')
            if first:
                lines.append({'id': c['id'], 'line': _first_line(first)})
    for c in book['owen_chants']:
        first = next((ln.get('pali_roman') for s in c['sections'] for ln in s['lines']
                      if ln.get('pali_roman')), '')
        if first:
            lines.append({'id': c['id'], 'line': _first_line(first)})
    for c in book['reflection_chants']:
        lines.append({'id': c['id'], 'line': _first_line(c['first_line'])})
    return sorted(lines, key=lambda e: _sort_key(e['line']))


def make_books(volumes):
    """The books to print: one, or the three volumes."""
    parts = number_parts(book_parts())
    owen_part = sum(1 for p in parts if p.get('number')) + 1
    common = {'owen_part': owen_part, 'reflections_part': owen_part + 1}
    if not volumes:
        return [dict(common, key='one', volume=None, parts=parts, full_front=True, day_guide=True,
                     owen_chants=OWEN_CHANTS, reflection_chants=REFLECTION_CHANTS,
                     out=os.path.join(ROOT, '_print', 'chanting-book-a4.pdf'))]
    by_volume = split_into_volumes(parts)
    books = []
    for v in VOLUMES:
        n = v['number']
        books.append(dict(
            common, key=f'volume-{n}', volume=v, parts=by_volume[n],
            full_front=(n == 1), day_guide=(n == 1),
            owen_chants=OWEN_CHANTS if OWEN_VOLUME == n else [],
            reflection_chants=REFLECTION_CHANTS if REFLECTIONS_VOLUME == n else [],
            out=os.path.join(ROOT, '_print', f'chanting-volume-{n}.pdf')))
    return books


def book_ids(book):
    """Everything in one book that the contents or an index gives a page for."""
    ids = [c['id'] for p in book['parts'] for c in p['chants']]
    ids += [c['id'] for c in book['owen_chants']]
    if book['owen_chants']:
        ids.append(OWEN_GLOSSARY['id'])
    ids += [c['id'] for c in book['reflection_chants']]
    ids += [g for g in GUIDE_IDS if g != 'guide-days' or book['day_guide']]
    if book.get('has_collage'):
        ids.append('collage')
    return ids


# Three layers print in their own colours, not the app's (Josh, 2026-12-14).
# A printed page cannot switch on the app's colour-blind mode, so the book
# has to work for everyone at once:
# - the app's green JaiScript and clay Pali look almost the same to
#   red-green colour-blind readers (about 1 in 12 men);
# - the app's Thai purple (#2D1B4E) is so dark it prints nearly black.
# These three were chosen together so that every pair of colours on a chant
# page stays clearly different in normal, deuteranope and protanope vision,
# and each passes 5.5:1 contrast on white: teal JaiScript, a deeper
# orange-brown Pali and a clear mid purple Thai. Change them together.
PRINT_LAYER_COLOURS = {
    'paiboon': '#006D6F',      # JaiScript: teal (app: green #1B6E1B)
    'pali_roman': '#9C4A00',   # Pali, romanised: orange-brown (app: #A0522D)
    'thai': '#8E44AD',         # Thai meaning: mid purple (app: #2D1B4E)
}


def app_colours():
    """The app's own colours, for the full-colour edition, read from the
    same places the app reads them: the palette in static/css/base.css and
    each layer's colour in chanting.CHANT_LAYERS. Nothing is copied by hand,
    so the printed book can never drift from /chanting, except the three
    layers PRINT_LAYER_COLOURS sets on purpose for print.

    Only the FIRST :root block counts. Later blocks (colour-blind mode, for
    one) override some values for readers who switch them on, and the book
    prints the default look."""
    with open(os.path.join(ROOT, 'static', 'css', 'base.css'), encoding='utf-8') as f:
        css = f.read()
    root = css[css.index(':root'):]
    root = root[:root.index('}')]
    palette = dict(re.findall(r'(--[\w-]+)\s*:\s*(#[0-9A-Fa-f]{3,6})', root))

    def resolve(value):
        # var(--name) or var(--name, fallback): the name if :root sets it,
        # otherwise the fallback, which may itself be a var().
        m = re.fullmatch(r'var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)', value.strip())
        if not m:
            return value.strip()
        if m.group(1) in palette:
            return palette[m.group(1)]
        if m.group(2):
            return resolve(m.group(2))
        raise KeyError(f'{m.group(1)} is not set in the :root block of base.css')

    layers = {layer['key']: resolve(layer['colour']) for layer in chanting.CHANT_LAYERS}
    layers.update(PRINT_LAYER_COLOURS)
    return {
        'layers': layers,
        'purple': palette['--royal-purple'],
        'red': palette['--temple-red'],
        'saffron': palette['--saffron-text'],
        'gold': palette['--royal-gold'],
        'brown': '#55483a',   # the app's title-english colour (chanting_chant.html)
    }


def render_html(template, book, books, pages, proof, pad_blank=False, colour='mono',
                collage_blank=False):
    """`pages` maps (book key, id) -> PDF page; empty on the first pass,
    when every number prints as a same-width placeholder."""
    home = {i: b for b in books for i in book_ids(b)}
    many = len(books) > 1

    def page(item_id):
        """The page of something in THIS book (contents, its own index)."""
        return str(pages.get((book['key'], item_id), '000'))

    def ref(item_id):
        """Where to find a chant anywhere in the edition: 'p. 123', or
        'Vol. 2, p. 123' when the edition is in volumes."""
        b = home.get(item_id)
        if b is None:
            return '—'
        n = pages.get((b['key'], item_id), '000')
        return f"Vol. {b['volume']['number']}, p. {n}" if many else f'p. {n}'

    chants_by_id = {c['id']: c for c in chanting.CHANTS}
    chants_by_id.update({c['id']: dict(c, title_pali=c['title']) for c in OWEN_CHANTS + REFLECTION_CHANTS})
    return template.render(
        pad_blank=pad_blank,
        colour=colour,
        page_material=PAGE_MATERIAL,
        app=app_colours() if colour == 'full' else {},
        spelling_font_url='file:///' + SPELLING_FONT.replace('\\', '/'),
        tight_chants=TIGHT_CHANTS,
        print_fonts_url='file:///' + PRINT_FONTS.replace('\\', '/'),
        book=chanting.BOOK,
        title=PRINT_TITLE,
        how=chanting.HOW_TO_USE,
        sections=chanting.CHANT_SECTIONS,
        commentary=commentary,
        parts=book['parts'],
        volume=book['volume'],
        volumes=VOLUMES if many else [],
        full_front=book['full_front'],
        day_guide=book['day_guide'],
        owen_chants=book['owen_chants'],
        owen_book=OWEN_BOOK,
        glossary=OWEN_GLOSSARY,
        owen_part=book['owen_part'],
        reflection_chants=book['reflection_chants'],
        reflections_part_title=REFLECTIONS_PART_TITLE,
        reflections_part=book['reflections_part'],
        occasions=OCCASIONS,
        photo_url=file_url(PHOTO) if os.path.exists(PHOTO) else None,
        # Only at the very back of the edition: the one book, or Volume 3.
        collage=({s: file_url(p) for s, p in COLLAGE.items()}
                 if book.get('has_collage') else None),
        collage_blank=collage_blank,
        monk_photos={k: file_url(os.path.join(MONK_PORTRAITS, f'{k}.jpg')) for k in MONK_KEYS
                     if os.path.exists(os.path.join(MONK_PORTRAITS, f'{k}.jpg'))},
        photo_caption=PHOTO_CAPTION,
        day_chants=DAY_CHANTS,
        daily_order=DAILY_ORDER,
        chant_by_id=chants_by_id,
        index_chants=index_entries(books),
        index_first_lines=first_line_entries(book),
        page=page,
        ref=ref,
        locator=locator,
        proof=proof,
        built_on=datetime.date.today().isoformat(),
    )


def print_pdf(chrome, html, pdf_path, workdir):
    html_path = os.path.join(workdir, 'book.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    subprocess.run([
        chrome,
        '--headless=new',
        '--disable-gpu',
        f'--user-data-dir={os.path.join(workdir, "profile")}',
        '--no-pdf-header-footer',
        '--generate-pdf-document-outline',
        # Gives the Google Fonts time to arrive before the page is printed.
        '--virtual-time-budget=20000',
        f'--print-to-pdf={pdf_path}',
        'file:///' + html_path.replace('\\', '/'),
    ], check=True, timeout=600, capture_output=True)
    if not os.path.exists(pdf_path):
        sys.exit('Chrome ran but wrote no PDF.')


def find_pages(pdf_path, chant_ids):
    """Which PDF page (1-based) each chant's locator text sits on."""
    import fitz  # PyMuPDF: imported here so the tests can load this script without it
    pages = {}
    with fitz.open(pdf_path) as doc:
        for number, page in enumerate(doc, start=1):
            text = page.get_text()
            for chant_id in chant_ids:
                if chant_id not in pages and locator(chant_id) in text:
                    pages[chant_id] = number
        total = doc.page_count
    return pages, total


# The commentary and English are set in 10pt, so that is the commonest text
# size in a correctly printed book. If anything on any page is wider than
# the page, Chrome shrinks EVERY page to fit and says nothing — an A5 volume
# once came out at 85% — and this is how that gets caught.
BODY_SIZE = 10   # raised from 8.5 after the teacher's review (text too small)


# Fonts Chrome falls back on when the chosen font lacks a letter. Finding one
# in the PDF means a letter is printed in a different typeface from the rest
# of its word — how ɛ ɔ ʉ ə first came out in the spelling layer. Roboto
# Mono is listed because it has no ɛ ɔ ʉ ǎ: finding it means the spelling
# font failed to load and Chrome fell back to the old one.
STAND_IN_FONTS = ('Arial', 'Times', 'Segoe', 'Calibri', 'Consolas', 'Courier',
                  'Lucida', 'Cambria', 'Leelawadee', 'RobotoMono')


def check_fonts_and_scale(pdf_path):
    import fitz  # PyMuPDF
    sizes = collections.Counter()
    stand_ins = collections.Counter()
    with fitz.open(pdf_path) as doc:
        for page in doc:
            for block in page.get_text('dict')['blocks']:
                for line in block.get('lines', []):
                    for span in line['spans']:
                        sizes[round(span['size'], 1)] += len(span['text'])
                        if any(name in span['font'] for name in STAND_IN_FONTS):
                            line_text = ''.join(s['text'] for s in line['spans'])
                            stand_ins[(span['text'].strip(), span['font'],
                                       line_text[:50])] += 1
        # Type 3 fonts are what Chrome makes of variable (e.g. Google Fonts)
        # files; printers' preflight checks often reject them.
        type3 = sum(1 for page in doc for f in page.get_fonts() if f[2] == 'Type3')
    if stand_ins:
        sample = '\n  '.join(f'{t!r} in {font}, in "{context}"'
                             for (t, font, context), _ in stand_ins.most_common(8))
        sys.exit(f'{os.path.basename(pdf_path)}: some letters were printed in a stand-in '
                 f'font, not the book\'s own:\n  {sample}')
    if type3:
        sys.exit(f'{os.path.basename(pdf_path)}: {type3} Type 3 fonts in the PDF — a font '
                 'is not loading from scripts/print_fonts (printers reject Type 3).')
    commonest = sizes.most_common(1)[0][0]
    if abs(commonest - BODY_SIZE) > 0.1:
        sys.exit(f'{os.path.basename(pdf_path)}: body text came out at {commonest}pt, '
                 f'not {BODY_SIZE}pt — Chrome has shrunk the pages to fit something '
                 'too wide. Find the overflowing line before printing.')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--final', action='store_true',
                        help='leave off the "proof copy" stamp')
    parser.add_argument('--volumes', action='store_true',
                        help='print the three-volume edition (chanting_volumes.py) '
                             'instead of the one-volume book')
    parser.add_argument('--colour', choices=['mono', 'two', 'full'], default='mono',
                        help='mono (default), two (black + red headings) or full (app colours)')
    args = parser.parse_args()

    unknown = sorted(set(SHORT) - {c['id'] for c in chanting.CHANTS})
    if unknown:
        sys.exit(f'chanting_print_short.py has entries for chants that do not exist: {unknown[:5]}')

    # The book still builds without the photo, but it is then shorter and
    # every later page number moves, so say so rather than drop it quietly.
    # (2026-11-22: the OneDrive folder was renamed and this went unnoticed.)
    if not os.path.exists(PHOTO):
        print(f'WARNING: photo not found, printing without it: {PHOTO}', flush=True)
    if not all(os.path.exists(p) for p in COLLAGE.values()):
        print(f"WARNING: collage not found, printing without it (run "
              f"scripts/build_chanting_collage.py): {COLLAGE['left']}", flush=True)

    chrome = find_chrome()
    env = Environment(loader=FileSystemLoader(os.path.join(ROOT, 'templates')),
                      autoescape=True)
    env.filters['book_spelling'] = book_spelling
    env.filters['pali_words'] = pali_words
    env.filters['pali_marked'] = pali_marked
    env.filters['halves'] = halves
    env.filters['cite_english'] = cite_english
    env.filters['cite_links'] = cite_links
    env.filters['is_verse_chant'] = is_verse_chant
    template = env.get_template('print/chanting_book_print.html')
    os.makedirs(os.path.join(ROOT, '_print'), exist_ok=True)
    proof = not args.final

    books = make_books(args.volumes)
    # Only at the very back of the edition: the one book, or Volume 3. The
    # contents lists it too (Josh, 2026-12-06), so it is checked like a chant.
    books[-1]['has_collage'] = all(os.path.exists(p) for p in COLLAGE.values())
    if args.colour != 'mono':
        suffix = {'two': '-two-colour', 'full': '-full-colour'}[args.colour]
        for b in books:
            b['out'] = b['out'][:-len('.pdf')] + suffix + '.pdf'
    temple_ids = [c['id'] for b in books for p in b['parts'] for c in p['chants']]
    if sorted(temple_ids) != sorted(c['id'] for c in chanting.CHANTS):
        sys.exit('The edition does not hold every chant exactly once.')
    if sum(bool(b['owen_chants']) for b in books) != 1 or \
            sum(bool(b['reflection_chants']) for b in books) != 1:
        sys.exit("Ajarn Owen's chants and the reflections must each be in exactly one book.")

    # Every book is laid out once with placeholder numbers; only then are all
    # pages known, because the occasion guide and the index in one volume
    # give pages in the others. Then every book is laid out again with the
    # real numbers, and must come out paginated exactly as before.
    with tempfile.TemporaryDirectory() as workdir:
        pages, totals, collage_blank = {}, {}, {}
        print('Pass 1: laying out...', flush=True)
        for book in books:
            first = os.path.join(workdir, f"{book['key']}-pass1.pdf")
            collage_blank[book['key']] = False
            print_pdf(chrome, render_html(template, book, books, {}, proof, colour=args.colour), first, workdir)
            # The collage is a facing pair, so its left page must be an even
            # (left-hand) page. If it is not, lay the book out again with a
            # blank page before it; that moves only what comes after it.
            at, _ = find_pages(first, ['collage'])
            if at.get('collage', 0) % 2:
                collage_blank[book['key']] = True
                print_pdf(chrome, render_html(template, book, books, {}, proof, colour=args.colour,
                                              collage_blank=True), first, workdir)
                at, _ = find_pages(first, ['collage'])
                if at.get('collage', 0) % 2:
                    sys.exit(f"{book['key']}: the collage would not land on a left-hand page.")
            found, totals[book['key']] = find_pages(first, book_ids(book))
            check_fonts_and_scale(first)
            missing = [i for i in book_ids(book) if i not in found]
            if missing:
                sys.exit(f"{book['key']}: {len(missing)} chants were not found in the PDF, "
                         f'e.g. {missing[:5]}')
            pages.update({(book['key'], i): n for i, n in found.items()})

        print('Pass 2: filling in the page numbers...', flush=True)
        for book in books:
            # Lulu prints only an even number of pages. An odd book gets one
            # blank page before the credit page, which keeps the credit on
            # the last page and moves no chant, so the numbers still hold.
            pad = bool(totals[book['key']] % 2)
            print_pdf(chrome, render_html(template, book, books, pages, proof, pad, args.colour,
                                          collage_blank[book['key']]),
                      book['out'], workdir)
            check, total2 = find_pages(book['out'], book_ids(book))
            if any(check.get(i) != pages[(book['key'], i)] for i in book_ids(book)) \
                    or totals[book['key']] + pad != total2:
                sys.exit(f"{book['key']}: the second pass paginated differently from the "
                         'first — the page numbers cannot be trusted. Nothing was fixed up.')
            name = f"Volume {book['volume']['number']}" if book['volume'] else 'The book'
            print(f"Done: {name}: {total2} A4 pages -> {book['out']}"
                  + (' (one blank page added to make the count even)' if pad else ''))

    long_left = sum(1 for cid in temple_ids
                    if not all(SHORT.get(cid, {}).get(s['key']) for s in chanting.CHANT_SECTIONS
                               if chanting.get_chant(cid).get(s['key'])))
    if long_left:
        print(f'  {long_left} chants still print their FULL commentary — '
              'no short version in chanting_print_short.py yet.')


if __name__ == '__main__':
    main()
