"""
Tests for the Lifetime Course (added 2026-12-03).

A one-off payment that opens Thai Reader's COURSE for good and never its AI.
The lessons cost almost nothing to serve to one more learner, so one payment
can cover them; every AI reply costs money for as long as someone asks, so it
cannot. The whole feature hangs on keeping those two apart: course gates read
content_tier(), the AI gates keep reading active_tier().

Stripe is stubbed throughout, as in test_payments.py.

Run with:  pytest tests/test_lifetime_course.py -v
"""

import os
import uuid
from unittest.mock import patch

import pytest

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("FLASK_SECRET_KEY", "test-secret")

from flask import session  # noqa: E402

import app as A  # noqa: E402
from app import (app, db, Payment, User, check_section_access,  # noqa: E402
                 SUBSCRIPTION_TIERS, LIFETIME_COURSE, SECTION_REQUIREMENTS)
from access import content_tier, active_tier  # noqa: E402


# ---------------------------------------------------------------------------
# The price and what it is
# ---------------------------------------------------------------------------

def test_lifetime_never_undercuts_the_annual_plan():
    """At or below £99 nobody would ever buy Thai Reader annual again."""
    assert LIFETIME_COURSE["price"] > SUBSCRIPTION_TIERS["basic"]["price_year"]


def test_lifetime_opens_thai_reader_and_nothing_higher():
    assert LIFETIME_COURSE["tier"] == "basic"


# ---------------------------------------------------------------------------
# Course gates open; AI stays shut (anonymous session path)
# ---------------------------------------------------------------------------

def access(section_id, **overrides):
    progress = {
        "xp": 0, "level": 10, "subscription_tier": "free",
        "is_developer": False, "monk_mode": False, "full_unlock": False,
        "lifetime_course": False,
        "alphabet_completed": True, "sections_unlocked": [], "sections_visited": [],
    }
    progress.update(overrides)
    with app.test_request_context():
        session["user_progress"] = progress
        return check_section_access(section_id), content_tier(), active_tier()


BASIC_SECTION = next(k for k, v in SECTION_REQUIREMENTS.items() if v["tier"] == "basic")
PRO_SECTION = next(k for k, v in SECTION_REQUIREMENTS.items() if v["tier"] == "pro")


def test_a_lifetime_owner_opens_thai_reader_sections():
    (allowed, _), _, _ = access(BASIC_SECTION, lifetime_course=True)
    assert allowed


def test_without_lifetime_the_same_section_stays_locked():
    (allowed, _), _, _ = access(BASIC_SECTION)
    assert not allowed


def test_lifetime_does_not_open_pro_sections():
    (allowed, _), _, _ = access(PRO_SECTION, lifetime_course=True)
    assert not allowed


def test_lifetime_raises_the_content_tier_but_not_the_ai_tier():
    """The line the whole feature rests on: active_tier() is what the AI
    gates read, and lifetime must leave it at free."""
    _, content, ai = access(BASIC_SECTION, lifetime_course=True)
    assert content == "basic"
    assert ai == "free"


def test_lifetime_never_lowers_a_pro_subscriber():
    _, content, _ = access(BASIC_SECTION, lifetime_course=True, subscription_tier="pro")
    assert content == "pro"


# ---------------------------------------------------------------------------
# Signed-in learner: the database decides
# ---------------------------------------------------------------------------

PASSWORD = "LifetimePass123"


@pytest.fixture
def user():
    tag = uuid.uuid4().hex[:8]
    with app.app_context():
        u = User(username=f"life_{tag}", email=f"life_{tag}@example.com",
                 password_hash="x", stripe_customer_id=f"cus_{tag}")
        u.set_password(PASSWORD)
        db.session.add(u)
        db.session.commit()
        uid, cus, name = u.id, u.stripe_customer_id, u.username
    yield {"id": uid, "customer": cus, "username": name}
    with app.app_context():
        Payment.query.filter_by(user_id=uid).delete()
        User.query.filter_by(id=uid).delete()
        db.session.commit()


def signed_in(user):
    c = app.test_client()
    r = c.post("/login", json={"identifier": user["username"], "password": PASSWORD})
    assert r.status_code == 200, r.get_data(as_text=True)
    return c


def post_event(client, event):
    with patch.object(A, "STRIPE_WEBHOOK_SECRET", "whsec_fake"), \
         patch("app.stripe.Webhook.construct_event", return_value=event), \
         patch("app.stripe.api_key", None):
        return client.post("/stripe/webhook", data=b"{}",
                           headers={"Stripe-Signature": "t=1,v1=fake"})


def lifetime_event(user, session_id="cs_life_1"):
    return {"type": "checkout.session.completed",
            "data": {"object": {"id": session_id, "customer": user["customer"],
                                "metadata": {"user_id": str(user["id"]), "kind": "lifetime"},
                                "amount_total": 14900, "currency": "gbp"}}}


def test_the_webhook_grants_lifetime_and_records_one_payment(user):
    client = app.test_client()
    assert post_event(client, lifetime_event(user)).status_code == 200
    post_event(client, lifetime_event(user))   # Stripe re-delivers
    with app.app_context():
        u = db.session.get(User, user["id"])
        assert u.lifetime_course is True
        # The subscription is untouched, so the AI stays exactly as it was.
        assert u.subscription_tier == "free"
        assert u.effective_tier == "free"
        rows = Payment.query.filter_by(user_id=user["id"]).all()
        assert [(r.kind, r.amount_pence) for r in rows] == [("lifetime", 14900)]
        assert rows[0].label == LIFETIME_COURSE["name"]


def test_a_lifetime_owner_is_still_refused_the_ai(user, monkeypatch):
    calls = []

    class FakeAgent:
        model = "claude-test"

        def chat(self, **kwargs):
            calls.append(kwargs)
            return {"success": True, "response": "stubbed", "mode": kwargs.get("mode"),
                    "tokens_used": {"input": 1, "output": 1}}

    monkeypatch.setattr(A, "ai_agent", FakeAgent())
    with app.app_context():
        u = db.session.get(User, user["id"])
        u.lifetime_course = True
        db.session.commit()
    body = signed_in(user).post("/api/ai/chat",
                                json={"message": "hello", "mode": "tutor"}).get_json()
    assert body["gate"] == "plan_required", body
    assert "Lifetime Course" in body["message"]
    assert calls == []


def test_a_subscriber_is_not_sold_lessons_they_already_have(user):
    with app.app_context():
        u = db.session.get(User, user["id"])
        u.subscription_tier, u.subscription_status = "basic", "active"
        db.session.commit()
    with patch("app.stripe.api_key", "sk_test_fake"), \
         patch("app.stripe.checkout.Session.create") as create:
        r = signed_in(user).get("/lifetime/stripe")
    assert r.status_code == 302
    create.assert_not_called()


def test_a_free_learner_is_sent_to_a_one_off_checkout_at_the_right_price(user):
    fake = type("S", (), {"url": "https://checkout.stripe.test/x"})()
    with patch("app.stripe.api_key", "sk_test_fake"), \
         patch("app.stripe.checkout.Session.create", return_value=fake) as create, \
         patch("app._checkout_customer_kwargs", return_value={}):
        r = signed_in(user).get("/lifetime/stripe")
    assert r.status_code == 303
    kwargs = create.call_args.kwargs
    assert kwargs["mode"] == "payment"
    assert kwargs["metadata"]["kind"] == "lifetime"
    price = kwargs["line_items"][0]["price_data"]
    assert price["unit_amount"] == 14900
    assert price["tax_behavior"] == "inclusive"


def test_the_pricing_and_policies_pages_say_the_ai_is_not_included():
    c = app.test_client()
    for page in ("/premium", "/policies"):
        body = c.get(page).get_data(as_text=True)
        assert LIFETIME_COURSE["name"] in body, page
        assert "£149" in body, page
        assert "not included" in body, page


# ---------------------------------------------------------------------------
# The AI Tutor plan: the AI on its own, for lifetime owners only
# ---------------------------------------------------------------------------

AI_PLAN = SUBSCRIPTION_TIERS["ai"]


def test_the_ai_plan_never_loses_money_on_its_heaviest_user():
    """Every allowance used every day for a month, at about 0.85p a message,
    must cost less than what reaches us after 20% VAT and Stripe's ~30p."""
    from app import AI_ONLY_DAILY_LIMIT, FREE_DHAMMA_DAILY_LIMIT
    worst_cost = (AI_ONLY_DAILY_LIMIT + FREE_DHAMMA_DAILY_LIMIT) * 30 * 0.0085
    kept = AI_PLAN["price"] / 1.2 - 0.30
    assert worst_cost < kept


def test_the_ai_plan_never_gives_more_messages_than_thai_reader():
    """Otherwise lifetime + AI Tutor would beat Thai Reader on AI for less."""
    from app import AI_ONLY_DAILY_LIMIT, BASIC_AI_DAILY_LIMIT
    assert AI_ONLY_DAILY_LIMIT <= BASIC_AI_DAILY_LIMIT


def test_the_ai_plan_is_cheaper_than_thai_reader_and_monthly_only():
    assert AI_PLAN["price"] < SUBSCRIPTION_TIERS["basic"]["price"]
    assert not AI_PLAN.get("price_year")


def test_the_ai_plan_opens_no_lessons_on_its_own():
    (allowed, _), content, ai = access(BASIC_SECTION, subscription_tier="ai")
    assert not allowed
    assert ai == "ai"


def test_lifetime_plus_ai_plan_opens_lessons_and_ai():
    (allowed, _), content, ai = access(BASIC_SECTION, subscription_tier="ai",
                                       lifetime_course=True)
    assert allowed
    assert content == "basic" and ai == "ai"


def test_the_ai_plan_tutor_allowance_is_its_own_number():
    from app import ai_pool_limit, AI_ONLY_DAILY_LIMIT, FREE_DHAMMA_DAILY_LIMIT
    assert ai_pool_limit("tutor", "ai") == AI_ONLY_DAILY_LIMIT
    assert ai_pool_limit("dhamma", "ai") == FREE_DHAMMA_DAILY_LIMIT


def test_without_a_lifetime_course_the_ai_plan_cannot_be_bought(user):
    with patch("app.stripe.api_key", "sk_test_fake"), \
         patch("app.stripe.checkout.Session.create") as create:
        c = signed_in(user)
        for url in ("/subscribe/ai", "/subscribe/ai/stripe", "/subscribe/ai/paypal"):
            r = c.get(url)
            assert r.status_code == 302 and "/premium" in r.headers["Location"], url
    create.assert_not_called()


def test_a_lifetime_owner_can_buy_the_ai_plan_monthly_only(user):
    with app.app_context():
        u = db.session.get(User, user["id"])
        u.lifetime_course = True
        db.session.commit()
    c = signed_in(user)
    page = c.get("/subscribe/ai?period=year").get_data(as_text=True)
    assert "Yearly" not in page
    assert "£5.99" in page
    fake = type("S", (), {"url": "https://checkout.stripe.test/x"})()
    with patch("app.stripe.api_key", "sk_test_fake"), \
         patch("app.stripe.checkout.Session.create", return_value=fake) as create, \
         patch("app._checkout_customer_kwargs", return_value={}):
        r = c.get("/subscribe/ai/stripe?period=year")   # a year asked for, a month given
    assert r.status_code == 303
    price = create.call_args.kwargs["line_items"][0]["price_data"]
    assert price["unit_amount"] == 599
    assert price["recurring"]["interval"] == "month"


def test_the_ai_plan_is_not_on_the_public_plan_grid():
    body = app.test_client().get("/premium").get_data(as_text=True)
    assert "/subscribe/ai\"" not in body
