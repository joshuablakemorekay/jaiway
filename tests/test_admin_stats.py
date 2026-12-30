"""/admin, Josh's private usage page (admin_stats.py).

These pin that the page stays hidden from everyone but developer mode, that
test-mode money never counts as real money, and that an expired "active"
subscription is not counted as paying.

Run with:  pytest tests/test_admin_stats.py -v
"""
import uuid
from datetime import datetime, timedelta

import pytest

import admin_stats
from app import Payment, app
from models import User, db, utcnow


@pytest.fixture
def people():
    tag = uuid.uuid4().hex[:8]
    with app.app_context():
        payer = User(username=f"ad_p_{tag}", email=f"ad_p_{tag}@example.com",
                     password_hash="x", subscription_tier="pro",
                     subscription_status="active",
                     current_period_end=utcnow() + timedelta(days=20))
        lapsed = User(username=f"ad_l_{tag}", email=f"ad_l_{tag}@example.com",
                      password_hash="x", subscription_tier="basic",
                      subscription_status="active",
                      current_period_end=utcnow() - timedelta(days=5))
        db.session.add_all([payer, lapsed])
        db.session.commit()
        refs = [f"cs_test_{tag}", f"cs_live_{tag}", f"in_old_{tag}"]
        db.session.add_all([
            Payment(user_id=payer.id, provider="stripe", provider_ref=refs[0],
                    kind="subscription", tier="pro", amount_pence=1999,
                    currency="gbp", created_at=utcnow()),
            Payment(user_id=payer.id, provider="stripe", provider_ref=refs[1],
                    kind="subscription", tier="pro", amount_pence=1999,
                    currency="gbp", created_at=utcnow()),
            Payment(user_id=lapsed.id, provider="stripe", provider_ref=refs[2],
                    kind="renewal", tier="basic", amount_pence=1199,
                    currency="gbp", created_at=datetime(2026, 10, 1)),
        ])
        db.session.commit()
        ids = {"payer": payer.id, "lapsed": lapsed.id,
               "payer_name": payer.username, "lapsed_name": lapsed.username,
               "refs": refs}
    yield ids
    with app.app_context():
        Payment.query.filter(Payment.provider_ref.in_(ids["refs"])).delete()
        User.query.filter(User.id.in_([ids["payer"], ids["lapsed"]])).delete()
        db.session.commit()


def client_for(developer=False):
    app.config["TESTING"] = True
    client = app.test_client()
    if developer:
        with client.session_transaction() as s:
            s["user_progress"] = {"is_developer": True}
    return client


def test_the_page_is_a_404_for_everyone_else():
    assert client_for().get("/admin").status_code == 404


def test_developer_mode_sees_the_page(people):
    page = client_for(developer=True).get("/admin")
    assert page.status_code == 200
    text = page.get_data(as_text=True)
    assert "Jaiway admin (private)" in text
    assert people["payer_name"] in text


def test_the_page_is_kept_out_of_search():
    response = client_for(developer=True).get("/admin")
    assert response.headers.get("X-Robots-Tag") == "noindex"


def test_test_mode_money_is_not_real_money(people):
    with app.app_context():
        refs = {p.provider_ref: admin_stats.is_real_money(p)
                for p in Payment.query.filter(Payment.provider_ref.in_(people["refs"]))}
    test_ref, live_ref, old_ref = people["refs"]
    assert refs[live_ref] is True
    assert refs[test_ref] is False      # a test checkout, even if made today
    assert refs[old_ref] is False       # before Stripe went live


def test_the_ai_warning_says_when_the_last_error_was():
    from app import AiUsage
    with app.app_context():
        row = AiUsage(feature="chat", outcome="error", error_type="out_of_budget",
                      # Recent, not a set date: /admin only counts the last 30 days.
                      created_at=utcnow() - timedelta(hours=1))
        db.session.add(row)
        db.session.commit()
        row_id = row.id
    try:
        text = client_for(developer=True).get("/admin").get_data(as_text=True)
        assert "credit or spend limit ran out" in text
        assert "Last error:" in text
    finally:
        with app.app_context():
            AiUsage.query.filter_by(id=row_id).delete()
            db.session.commit()


def test_an_expired_active_plan_is_not_counted_as_paying(people):
    with app.app_context(), app.test_request_context():
        paying = {u.id for u in admin_stats.collect_stats()["paying"]}
    assert people["payer"] in paying
    assert people["lapsed"] not in paying
