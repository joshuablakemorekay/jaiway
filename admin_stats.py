"""/admin — Josh's private "is anyone using Jaiway?" page.

One screen that answers the questions that otherwise need a database client
or a script: how many accounts, who signed up lately, who is really paying,
what money came in, and whether the AI tutor is working.

Developer mode only, the same gate as /live-lessons/private and
/reviews/private. Anyone else gets a 404, so the page doesn't advertise that
it exists. Read-only: it never writes to the database.

Test money is kept out of the totals. Stripe ran in TEST mode until
2026-11-05, and the test payments from before then are still in the payments
table (and two of Josh's own test subscriptions still say "active"). A payment
only counts as real money when it was made on or after STRIPE_LIVE_SINCE and
its reference isn't a test one. "Paying now" uses User.effective_tier, which
already ignores a plan whose paid period has run out.

Like the other modules this never imports app.py. app.py calls init_app(app).
"""

from collections import Counter
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, render_template, session
from sqlalchemy import func

from models import User, db, utcnow

bp = Blueprint('admin_stats', __name__)

STRIPE_LIVE_SINCE = datetime(2026, 11, 5)
# activity.py started recording last_active_on on this day. Before it, the
# column is empty for everyone, so "active" counts only mean anything after.
ACTIVITY_TRACKED_SINCE = date(2026, 11, 18)
RECENT_ACCOUNTS = 50


def is_real_money(payment):
    """True for a live payment, False for one made in Stripe/PayPal test mode."""
    return (payment.created_at >= STRIPE_LIVE_SINCE
            and '_test_' not in (payment.provider_ref or ''))


def _ai_models():
    # AiUsage and Payment are defined in app.py, which this module must not
    # import at load time (app.py imports us). By the time a request arrives
    # app.py has finished loading, so the import is safe here.
    from app import AiUsage, Payment
    return AiUsage, Payment


def collect_stats(today=None):
    """Every number on the page, as a plain dict (easy to test)."""
    AiUsage, Payment = _ai_models()
    now = utcnow()
    today = today or now.date()

    users = User.query.order_by(User.created_at.desc()).all()

    def joined_within(days):
        return sum(1 for u in users if u.created_at >= now - timedelta(days=days))

    def active_within(days):
        return sum(1 for u in users
                   if u.last_active_on and u.last_active_on > today - timedelta(days=days))

    paying = [u for u in users if u.effective_tier in ('basic', 'pro')]

    payments = Payment.query.order_by(Payment.created_at.desc()).all()
    real = [p for p in payments if is_real_money(p)]
    usernames = {u.id: u.username for u in users}

    month_start = now - timedelta(days=30)
    ai_rows = (db.session.query(AiUsage.outcome, AiUsage.error_type,
                                func.count(AiUsage.id))
               .filter(AiUsage.created_at >= month_start)
               .group_by(AiUsage.outcome, AiUsage.error_type).all())
    ai_by_outcome = Counter()
    ai_errors = Counter()
    for outcome, error_type, n in ai_rows:
        ai_by_outcome[outcome] += n
        if outcome == 'error':
            ai_errors[error_type or 'unknown'] += n
    ai_people = (db.session.query(func.count(func.distinct(AiUsage.user_id)))
                 .filter(AiUsage.created_at >= month_start,
                         AiUsage.user_id.isnot(None)).scalar()) or 0
    last_ai = db.session.query(func.max(AiUsage.created_at)).scalar()
    # The warning box stays up for 30 days after an error, so it must say when
    # the last one happened — otherwise a problem fixed weeks ago looks current.
    last_ai_error = (db.session.query(func.max(AiUsage.created_at))
                     .filter(AiUsage.outcome == 'error').scalar())

    by_month = Counter(u.created_at.strftime('%Y-%m') for u in users)
    by_source = Counter((u.signup_source or '(direct)') for u in users
                        if u.created_at >= now - timedelta(days=90))

    return {
        'total_accounts': len(users),
        'joined_7': joined_within(7),
        'joined_30': joined_within(30),
        'active_7': active_within(7),
        'active_30': active_within(30),
        'activity_tracked_since': ACTIVITY_TRACKED_SINCE,
        'paying': paying,
        'pass_holders': sum(1 for u in users if u.full_unlock),
        'real_payments': real,
        'real_total_pence': sum(p.amount_pence or 0 for p in real),
        'test_payment_count': len(payments) - len(real),
        'stripe_live_since': STRIPE_LIVE_SINCE,
        'usernames': usernames,
        'ai_total': sum(ai_by_outcome.values()),
        'ai_ok': ai_by_outcome.get('ok', 0),
        'ai_by_outcome': dict(ai_by_outcome),
        'ai_errors': dict(ai_errors),
        'ai_people': ai_people,
        'last_ai': last_ai,
        'last_ai_error': last_ai_error,
        'by_month': sorted(by_month.items()),
        'by_source': by_source.most_common(),
        'recent_accounts': users[:RECENT_ACCOUNTS],
    }


@bp.route('/admin')
def admin_page():
    if not session.get('user_progress', {}).get('is_developer'):
        abort(404)   # 404, not 403: don't advertise that the page exists
    return render_template('admin_stats.html', s=collect_stats())


def init_app(app):
    app.register_blueprint(bp)
