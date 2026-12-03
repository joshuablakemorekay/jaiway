"""What each plan includes and costs: the price list and the numbers it quotes.

SUBSCRIPTION_TIERS is the price list every page reads. The AI allowances, Pro's
fair-use ceiling and the Pronunciation switch live beside it because the plans'
feature lists quote them, so changing a number here changes the page too.

Only the NUMBERS live here. The code that spends the AI allowances (the pools,
which modes are free) stays in app.py, which imports these names back.
"""

import os


# AI limits. Since 2026-11-21 the AI is for PAYING plans only: Thai Reader gets
# the Tutor and Dhamma modes with a daily allowance, Pro gets every mode up to a
# fair-use ceiling. Free gets none. Every reply is paid for out of Josh's own
# pocket, there were no subscribers yet to cover it, and the old free taste
# (5 tutor + 5 Dhamma a day, counted in the session cookie) could be reset by
# clearing cookies, so it was an open tap on the API bill. Settled with Josh
# 2026-11-21. The Dhamma PAGES stay free to everyone; only asking the AI a
# question needs a plan.
#
# The allowances are counted in the ai_usage table per account now, not in
# the session (app._ai_usage_today), so clearing cookies resets nothing.
#
# History: Thai Reader's 15 was set on 2026-06-06 on Haiku; Free was a taste of
# 5 from 2026-10-14 until it was removed. Thai Reader cut from 15 to 10 with
# Josh on 2026-12-03, before anyone had subscribed, so nobody lost what they
# bought; it now matches the AI Tutor plan. Pro keeps its own ceiling below.
FREE_AI_DAILY_LIMIT = 0                        # Free has no AI (see above)


BASIC_AI_DAILY_LIMIT = 10                      # tutor messages/day, Thai Reader


# The Dhamma gets its OWN daily allowance, drawn from a separate counter.
#
# Sharing one pool quietly broke the promise made just above. Tutor and Dhamma
# both spent the same 15, so a learner who drilled Thai vocabulary all morning
# and then asked a question about the precepts was told to come back tomorrow
# or upgrade. The teaching was never behind the paywall, but the question about
# it sat behind a language-study budget — the same line, reached by a side
# door.
#
# This is added ON TOP of the tutor allowance rather than reserved out of it.
# Reserving would have cut everyone's tutor allowance (then 15) to 10 to fund a
# fix for a promise we had already made; nobody should lose something so that
# we can keep our word. At about 0.85p a message on Sonnet 5.5 it is about 4p
# a day for someone who exhausts it daily, which almost nobody will.
#
# The name is older than the paid-only rule: this is now the daily Dhamma
# allowance for Thai Reader. (Pro has no pools, just the fair-use ceiling.)
FREE_DHAMMA_DAILY_LIMIT = 5


# Pro is "unlimited" in the sense that matters to a learner, but not literally:
# without a ceiling, one subscriber could run up more in API costs than they pay.
# Was 150 on Haiku 4.5 at 0.285p a message. Sonnet 5.5 (2026-10-09) costs about
# 0.85p for a fresh message and 0.3p for a cached follow-up in the same chat, so
# 150 a day could cost more than the £16.58 a month annual Pro brings in. 75
# (2026-10-09) cost about £10 a month on a realistic mix of fresh and follow-up
# messages, but someone sending 75 fresh messages every day cost about £19,
# which is a loss on the annual plan. Cut to 40 with Josh on 2026-11-21: even
# that worst case (40 x 30 days x 0.85p) is about £10, so every Pro subscriber
# is profitable however they use it. 40 is still double Thai Reader's whole
# daily allowance (10 tutor + 5 Dhamma since 2026-12-03), so Pro stays clearly worth paying for
# (test_the_ceiling_is_well_above_the_thai_reader_allowance). The Anthropic
# Console spend limit is the hard backstop if anyone ever finds a pattern that
# costs more.
#
# Anyone who reaches it is not studying, and the reply says so kindly and
# invites them to get in touch rather than treating them as an abuser.
PRO_FAIR_USE_DAILY = 40


# The AI Tutor plan: the AI on its own, for Lifetime Course owners only, so a
# lifetime buyer who wants the AI is not charged again for lessons they own.
# Settled with Josh 2026-12-03: £5.99 a month, 10 tutor messages a day, plus
# the same separate 5 Dhamma questions as Thai Reader. Fewer than Thai
# Reader's 15 at first; Thai Reader came down to 10 the same day, so the two
# now match and the difference is the lessons. The price is VAT-inclusive, so
# about £4.70 reaches us after VAT and Stripe; the heaviest possible use
# (10 + 5 every day at about 0.85p a message) costs about £3.80 a month, so it
# never loses money. First set at £6.99, lowered the same day: that valued
# Thai Reader's lessons at only £3 a month, which felt steep to someone who
# had just paid £149 for them. £7.99 was turned down for the same reason.
# Don't go below about £5: at £4.99 the heaviest user only just breaks even.
AI_ONLY_DAILY_LIMIT = 10


# Pronunciation Analysis (🎤 Say it) is built but HIDDEN until a native speaker
# has tried it (docs/pronunciation-review-*.xlsx): it cannot yet tell the mid
# tone from the low one, and it should not be sold in Pro before someone who
# hears Thai tones natively says its scores are fair. Two Render settings:
#   PRONUNCIATION_TESTERS  usernames (comma-separated) who see it meanwhile,
#                          so the reviewer can test it on their Pro account
#   PRONUNCIATION_LIVE=1   on for every Pro learner, with its Premium card and
#                          Pro feature line
# Render restarts the app when a setting changes, so no code change is needed.
PRONUNCIATION_LIVE = os.environ.get('PRONUNCIATION_LIVE', '').strip() == '1'


def pronunciation_testers():
    raw = os.environ.get('PRONUNCIATION_TESTERS', '')
    return {name.strip().lower() for name in raw.split(',') if name.strip()}


# Subscription tiers
SUBSCRIPTION_TIERS = {
    'free': {
        'name': 'FREE Explorer (FREE)',
        'price': 0,
        'features': [
            '✓ Thai alphabet — chart, flashcards & quiz',
            '✓ Survival Thai — phrases to start speaking straight away',
            '✓ Personal learning path, with weekly targets',
            '✓ Theravada Buddhism teachings, and how to practise them anywhere',
            '✓ The Chanting Book — 305 chants with commentary',
            '✓ Dhamma talks, in Thai and English wherever a translation exists',
            '✓ Pra Kru Bob Dhamma articles',
            '✓ Guided meditation sessions, timer & techniques',
            '✓ JaiScript guide',
            '✓ Thai & Buddhist calendar',
            '✓ Expat2000 — a guide to setting up life in Thailand',
            '✓ Progress tracking & levelling',
        ],
        'max_level_access': 5,
    },
    'basic': {
        'name': 'Thai Reader (Basic)',
        'price': 9.99,
        # Annual is priced at ten months, so a year up front saves two. It is a
        # separate number rather than a computed discount because the round
        # figure is the offer — £99 reads as a price, £99.90 reads as arithmetic.
        'price_year': 99.00,
        'features': [
            '✓ Everything in FREE',
            '✓ Vowels, syllables & Read & Write Script',
            '✓ Tones & consonant classes',
            '✓ Vocabulary, grammar & lessons',
            '✓ Sentences & conversations, with audio',
            '✓ Listening quizzes & a sentence tile builder',
            '✓ Culture, formality, register & gender guides',
            '✓ Themed exercise sets',
            '✓ Tour Guide & Business Thai',
            f'✓ AI Thai tutor — {BASIC_AI_DAILY_LIMIT} messages a day',
            f'✓ AI Dhamma Q&A — {FREE_DHAMMA_DAILY_LIMIT} questions a day, on its own allowance',
            '✓ 2x points multiplier',
        ],
        'max_level_access': 7,
        'points_multiplier': 2,
    },
    'pro': {
        'name': 'Thai Master (Pro)',
        'price': 19.99,
        'price_year': 199.00,
        'features': [
            '✓ Everything in Thai Reader',
            f'✓ Unlimited AI chat — every mode, fair use up to {PRO_FAIR_USE_DAILY}/day',
            '✓ AI conversation partner with roleplay scenarios',
            '✓ Culture AI Q&A',
            '✓ AI exercise generator',
            '✓ AI translator, English to Thai and back — type it or send a photo',
            *(['✓ Pronunciation Analysis — see your tone next to the model\'s']
              if PRONUNCIATION_LIVE else []),
            '✓ Thai–English dictionary',
            '✓ 3x points multiplier',
            '✓ Priority support',
        ],
        'max_level_access': 10,
        'points_multiplier': 3,
    },
    # Not a plan anyone can pick from the grid: 'lifetime_only' hides it from
    # the plan lists and /subscribe refuses it without a Lifetime Course. It
    # opens no lessons itself (access.TIER_RANK puts it level with free); the
    # lessons come from the Lifetime Course. Monthly only: no price_year.
    'ai': {
        'name': 'AI Tutor',
        'price': 5.99,
        'lifetime_only': True,
        'features': [
            f'✓ AI Thai tutor — {AI_ONLY_DAILY_LIMIT} messages a day',
            f'✓ AI Dhamma Q&A — {FREE_DHAMMA_DAILY_LIMIT} questions a day, on its own allowance',
        ],
        'max_level_access': 5,
    },
}


# Lifetime Course: pay once, keep the Thai Reader COURSE for good. NO AI.
#
# Settled with Josh 2026-12-03. The course costs almost nothing to serve to one
# more learner once it is built, so a one-off price can pay for it. The AI
# cannot be sold that way: every message costs money for as long as someone
# keeps asking, so a single payment would be spent and then lose money every
# month after. A lifetime buyer who wants the AI subscribes like anyone else
# (no AI-only add-on at launch; build one if lifetime buyers ask).
#
# It opens Thai Reader's sections and points multiplier only. Pro's sections
# (the dictionary, the premium pages) stay Pro, as reasons to upgrade.
#
# £149 is fifteen months of Thai Reader: half as much again as the £99 annual
# plan, so it never undercuts it, and in line with what Ling charges.
# "Lifetime" means for as long as Jaiway runs (said on /policies).
LIFETIME_COURSE = {
    'name': 'Lifetime Course',
    'price': 149.00,
    'tier': 'basic',          # the plan whose COURSE it opens, never its AI
    'blurb': ('Pay once and keep every Thai Reader lesson for good: reading and writing, '
              'tones, vocabulary, grammar, sentences with audio, culture guides, '
              'Tour Guide and Business Thai.'),
    'not_included': 'The AI tutor is not included. Lifetime owners can add it any time for a small monthly fee.',
}
