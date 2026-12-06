"""Corrections to the temple printing — the corrected edition (Josh, 2026-12-06).

`chanting.py` is the faithful transcription of the temple book: every chant
there reads exactly as the page is printed, misprints and all, and it is not
edited to correct them. The reviewed corrections live HERE instead, numbered
by the teachers' questionnaire (docs/chanting-teacher-checks.md, items 1–36),
and `apply_corrections()` lays them over the chants when `chanting` loads. So
the app and the printed edition show the corrected text, and every corrected
line carries what the temple book prints, which both of them show as a note.

Each entry names a chant by id and a verse by its `number` (None for the
chant's title), then the edits: (layer, printed text, corrected text). Every
edit must find its printed text exactly once in that layer, or loading stops —
so a correction can never land in the wrong place or silently do nothing.
Only the layers a correction affects are touched.

`printed` is what the note quotes: the printed form of the main layer.
`note` adds a sentence where the questionnaire asked for one.
"""

CORRECTIONS = [
    {'item': 1, 'chant': 'kham-choen-bucha-phitsadan', 'verse': 5,
     'edits': [('pali', 'สัพพะทุกขูกะสะมะ', 'สัพพะทุกขูปะสะมะ'),
               ('pali_roman', 'sabbadukkhūkasama', 'sabbadukkhūpasama')]},
    {'item': 2, 'chant': 'kham-prakat-ubosot', 'verse': 4,
     'edits': [('thai', 'จงสมาทานองค์ 5 ประการนั้นโดยเคารพ', 'จงสมาทานองค์ 8 ประการนั้นโดยเคารพ'),
               ('paiboon', 'oŋ hâa bprà-gaan', 'oŋ bpɛ̀ɛt bprà-gaan')]},
    {'item': 3, 'chant': 'parittakarana-patha', 'verse': 6,
     'edits': [('pali', 'อิทัมปิ สังเฆ', 'อิทัมปิ ธัมเม'),
               ('pali_roman', 'idampi saṅghe', 'idampi dhamme'),
               ('english', 'a precious jewel in the Sangha', 'a precious jewel in the Dhamma')]},
    {'item': 4, 'chant': 'bot-khat-sikkhabot-10', 'verse': 1,
     'edits': [('pali', 'มะหาการุณิโก มุน,', 'มะหาการุณิโก มุนี,'),
               ('pali_roman', 'mahākāruṇiko mun,', 'mahākāruṇiko munī,')]},
    {'item': 6, 'chant': 'sarabhanna-gatha-visakha', 'verse': 12,
     'edits': [('pali', 'กะโรนาตา', 'กะโรนตา'),
               ('pali_roman', 'karonātā', 'karontā')]},
    {'item': 6, 'chant': 'sarabhanna-gatha-visakha', 'verse': 15,
     'edits': [('pali', 'เอกัตตะ', 'เอกัตถะ'),
               ('pali_roman', 'ekatta ', 'ekattha ')]},
    {'item': 7, 'chant': 'sarabhanna-gatha-atthami', 'verse': 3,
     'edits': [('pali', 'สัพพะคัมธานัง', 'สัพพะคันธานัง'),
               ('pali_roman', 'sabbagaṃdhānaṃ', 'sabbagandhānaṃ')]},
    {'item': 8, 'chant': 'sarabhanna-gatha-magha', 'verse': 4,
     'edits': [('pali', 'มาฆะทานัง', 'มาคะธานัง'),
               ('pali_roman', 'māghadānaṃ', 'māgadhānaṃ')],
     'note': 'An editorial correction from the Pāli meaning (of the Magadhans); '
             'the older spelling also circulates in Thai printings.'},
    {'item': 9, 'chant': 'ovada-patimokkhadi-patha', 'verse': 42,
     'edits': [('pali', 'วิหะระต,', 'วิหะระติ,'),
               ('pali_roman', 'viharata,', 'viharati,')]},
    {'item': 10, 'chant': 'sambuddhe', 'verse': None,
     'edits': [('title_thai', 'สัมพัทเธ', 'สัมพุทเธ'),
               ('title_pali', 'Sambaddhe', 'Sambuddhe')]},
    {'item': 11, 'chant': 'dasanathakarana-dhamma-suttam', 'verse': 7,
     'edits': [('pali', 'ธัมมะกาโม โหต,', 'ธัมมะกาโม โหติ,')]},
    {'item': 12, 'chant': 'bhikkhu-aparihaniyadhamma-suttam', 'verse': 2,
     'edits': [('pali', 'วุฑติเยวะ', 'วุฑฒิเยวะ')]},
    {'item': 12, 'chant': 'bhikkhu-aparihaniyadhamma-suttam', 'verse': 5,
     'edits': [('pali', 'วุฑติเยวะ', 'วุฑฒิเยวะ')]},
    {'item': 13, 'chant': 'ratana-suttam-chet-tamnan', 'verse': 21,
     'edits': [('pali', 'เตนะ นะโม นะ', 'เตนะ สะโม นะ'),
               ('pali_roman', 'tena namo na', 'tena samo na')]},
    {'item': 14, 'chant': 'dhajagga-parittam-chet-tamnan', 'verse': 2,
     'edits': [('pali', 'โน เจ ธัมมัง อะนุสสะเรยยาถะ อะถะ สังฆัง อะนุสสะเรยยาถะ',
                'โน เจ มัง อะนุสสะเรยยาถะ, อะถะ ธัมมัง อะนุสสะเรยยาถะ'),
               ('pali_roman', 'no ce dhammaṃ anussareyyātha atha saṅghaṃ anussareyyātha',
                'no ce maṃ anussareyyātha, atha dhammaṃ anussareyyātha'),
               ('english', 'If you do not recollect the Dhamma, then recollect the Sangha.',
                'If you do not recollect me, then recollect the Dhamma.')],
     'printed': 'โน เจ ธัมมัง อะนุสสะเรยยาถะ อะถะ สังฆัง อะนุสสะเรยยาถะ'},
    {'item': 15, 'chant': 'mahasamaya-suttam', 'verse': 2,
     'edits': [('pali', 'ปาสาริตัง', 'ปะสาริตัง'),
               ('pali_roman', 'pāsāritaṃ', 'pasāritaṃ')]},
    {'item': 16, 'chant': 'mahasamaya-suttam', 'verse': 82,
     'edits': [('pali', 'สะมิตัง วะนัง', 'สะมิติง วะนัง'),
               ('pali_roman', 'samitaṃ vanaṃ', 'samitiṃ vanaṃ')]},
    {'item': 17, 'chant': 'mahasamaya-suttam', 'verse': 93,
     'edits': [('pali', 'สัญหาหิ', 'สัณ๎หาหิ'),
               ('pali_roman', 'Sañhāhi', 'Saṇhāhi')]},
    {'item': 18, 'chant': 'mahasamaya-suttam', 'verse': 76,
     'edits': [('pali', 'วิฏุโต สะหะ', 'วิฏุโฏ สะหะ'),
               ('pali_roman', 'viṭuto saha', 'viṭuṭo saha'),
               ('english', 'Viṭuta', 'Viṭuṭa')],
     'note': 'This follows the Siamese reading.'},
    {'item': 20, 'chant': 'mahasamaya-suttam', 'verse': 148,
     'edits': [('pali', 'สันนังกุมาโร', 'สะนังกุมาโร'),
               ('pali_roman', 'Sannaṅkumāro', 'Sanaṅkumāro')],
     'note': 'The chosen Siamese reading; สันนังกุมาโร is also attested in Thai chanting.'},
    {'item': 21, 'chant': 'mahasamaya-suttam', 'verse': 150,
     'edits': [('pali', 'อุปปันโน ชุติมันโต', 'อุปะปันโน ชุติมันโต'),
               ('pali_roman', 'Uppanno jutimanto', 'Upapanno jutimanto')]},
    {'item': 22, 'chant': 'girimananda-suttam', 'verse': 6,
     'edits': [('pali', 'อารัญญะคะโต', 'อะรัญญะคะโต'),
               ('pali_roman', 'āraññagato', 'araññagato')]},
    {'item': 23, 'chant': 'girimananda-suttam', 'verse': 6,
     'edits': [('pali', 'พะหุทุกโข อะยัง กาโย', 'พะหุทุกโข โข อะยัง กาโย'),
               ('pali_roman', 'bahudukkho ayaṃ kāyo', 'bahudukkho kho ayaṃ kāyo')]},
    {'item': 24, 'chant': 'girimananda-suttam', 'verse': 6,
     'edits': [('pali', 'ทัณฑุ กัณฑุ กัจฉุ', 'ทัททุ กัณฑุ กัจฉุ'),
               ('pali_roman', 'daṇḍu kaṇḍu kacchu', 'daddu kaṇḍu kacchu')]},
    {'item': 25, 'chant': 'ratanattayappanamagatha-plae', 'verse': 13,
     'edits': [('thai', 'เช่นนี้นี้', 'เช่นนี้'),
               ('paiboon', 'chên-níi níi,', 'chên-níi,')]},
    {'item': 26, 'chant': 'kham-aradhana-sadaeng-tham', 'verse': 2,
     'edits': [('pali', 'กัตอัญชะลี', 'กะตัญชะลี')]},
    {'item': 26, 'chant': 'kham-aradhana-sadaeng-tham-phisadan', 'verse': 2,
     'edits': [('pali', 'กัตอัญชะลี', 'กะตัญชะลี')]},
    {'item': 27, 'chant': 'gatha-dap-thian-chai', 'verse': 17,
     'edits': [('pali', 'ปะริวัณณะนี', 'ปะริวัณณะยี'),
               ('pali_roman', 'parivaṇṇanī', 'parivaṇṇayī')]},
    {'item': 30, 'chant': 'kham-suat-kammawaca-upasombot', 'verse': 42,
     'edits': [('pali', 'อุปัชเฌเยนะ', 'อุปัชฌาเยนะ'),
               ('pali_roman', 'upajjheyena', 'upajjhāyena')]},
    {'item': 31, 'chant': 'gathajinabanjara', 'verse': 22,
     'edits': [('pali_roman', 'ātānāṭiyasuttakaṃ', 'āṭānāṭiyasuttakaṃ')]},
    {'item': 32, 'chant': 'yod-phrakantraipidok', 'verse': 54,
     'edits': [('pali_roman', 'catutṭhajhāna', 'catutthajhāna')]},
    {'item': 32, 'chant': 'yod-phrakantraipidok', 'verse': 59,
     'edits': [('pali_roman', 'nevasaññānāsaññayatana', 'nevasaññānāsaññāyatana'),
               ('pali_roman', 'samādhiñaṇa', 'samādhiñāṇa')],
     'printed': 'nevasaññānāsaññayatana … samādhiñaṇa'},
    {'item': 32, 'chant': 'yod-phrakantraipidok', 'verse': 68,
     'edits': [('pali_roman', 'dīmasaṃaṇkhu', 'dī ma saṃ aṅ khu')]},
    {'item': 32, 'chant': 'yod-phrakantraipidok', 'verse': 74,
     'edits': [('pali_roman', 'sarañaṃ', 'saraṇaṃ')]},
    {'item': 32, 'chant': 'yod-phrakantraipidok', 'verse': 85,
     'edits': [('pali_roman', 'sāvakasañgho', 'sāvakasaṅgho')]},
    {'item': 32, 'chant': 'vipassit', 'verse': 1,
     'edits': [('pali_roman', 'vināssantu', 'vinassantu')],
     'note': 'vināssantu is the older printed reading.'},
    {'item': 32, 'chant': 'vipassit-thai', 'verse': 1,
     'edits': [('pali', 'วินาสสันตุ', 'วินัสสันตุ'),
               ('pali_roman', 'vināssantu', 'vinassantu')],
     'note': 'วินาสสันตุ is the older printed reading.'},
    {'item': 33, 'chant': 'kham-phae-metta-tua-eng', 'verse': 6,
     'edits': [('thai', 'ข้าพเจ้ามี่ความสุขกาย', 'ข้าพเจ้ามีความสุขกาย'),
               ('paiboon', 'mîi kwaam', 'mii kwaam')]},
    {'item': 34, 'chant': 'rabiap-suat-mon-ngan-phithi-mongkhon', 'verse': 17,
     'edits': [('thai', 'จักขุมันตัสสะ สีรีมะโต', 'จักขุมันตัสสะ สิรีมะโต'),
               ('english', 'sīrīmato', 'sirīmato')]},
    {'item': 34, 'chant': 'rabiap-suat-chet-tamnan-yang-tem-thi', 'verse': 18,
     'edits': [('thai', 'จักขุมันตัสสะ สีรีมะโต', 'จักขุมันตัสสะ สิรีมะโต'),
               ('english', 'sīrīmato', 'sirīmato')]},
    {'item': 35, 'chant': 'kham-samathan-sin', 'verse': 2,
     'edits': [('pali', 'สะทามิยามิ', 'สะมาทิยามิ'),
               ('pali_roman', 'sadāmiyāmi', 'samādiyāmi')]},
    {'item': 36, 'chant': 'kham-apalok-kathin-baep-2-rup', 'verse': 6,
     'edits': [('thai', 'สัทธสัญญาสาธุการ', 'สัททสัญญาสาธุการ')]},
]


def apply_corrections(chants, corrections=CORRECTIONS, strict=True):
    """Lay the corrections over `chants` in place.

    A corrected verse (or, for a title, the chant) gains a `corrections` list
    of {'item', 'printed', 'note'} for the page to show under it. Raises if any
    printed text is not found exactly once where its entry says it is.

    `strict=False` is for a partial record of the book — one page's batch
    file, which holds only the verses that page prints. There a correction
    whose chant, verse or text is not present is skipped, not an error."""
    by_id = {c['id']: c for c in chants}
    for entry in corrections:
        chant = by_id.get(entry['chant'])
        if chant is None and not strict:
            continue
        if entry['verse'] is None:
            target = chant
        else:
            target = next((v for v in chant.get('verses') or []
                           if v.get('number') == entry['verse']), None)
            if target is None and not strict:
                continue
        for layer, printed, corrected in entry['edits']:
            text = target.get(layer) or ''
            if not strict and text.count(printed) != 1:
                continue
            if text.count(printed) != 1:
                raise ValueError(f"Correction {entry['item']}: {printed!r} is in "
                                 f"{entry['chant']} {entry['verse']} {layer} "
                                 f"{text.count(printed)} times, not once.")
            target[layer] = text.replace(printed, corrected)
        if not strict:
            continue
        target.setdefault('corrections', []).append({
            'item': entry['item'],
            'printed': entry.get('printed', entry['edits'][0][1]),
            'note': entry.get('note', ''),
        })
    return chants
