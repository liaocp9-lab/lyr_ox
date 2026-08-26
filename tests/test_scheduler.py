from datetime import datetime, timedelta

from vocab.models import CardState, Rating
from vocab.scheduler import MIN_EASE, RELEARN_INTERVAL_DAYS, SM2Scheduler

NOW = datetime(2026, 8, 25, 12, 0, 0)


def make_state(**kw):
    base = {"card_id": "c1", "user_id": "u1"}
    base.update(kw)
    return CardState(**base)


def test_new_card_good():
    s = SM2Scheduler().review(make_state(), Rating.GOOD, NOW)
    assert s.repetitions == 1
    assert s.interval_days == 1.0
    assert s.ease_factor == 2.5
    assert datetime.fromisoformat(s.due_at) == NOW + timedelta(days=1)


def test_new_card_easy():
    s = SM2Scheduler().review(make_state(), Rating.EASY, NOW)
    assert s.interval_days == 3.0
    assert s.ease_factor == 2.65


def test_good_chain_grows():
    sch = SM2Scheduler()
    s1 = sch.review(make_state(), Rating.GOOD, NOW)
    s2 = sch.review(s1, Rating.GOOD, NOW + timedelta(days=1))
    assert s2.repetitions == 2
    assert s2.interval_days == 2.5
    s3 = sch.review(s2, Rating.GOOD, NOW + timedelta(days=4))
    assert s3.repetitions == 3
    assert s3.interval_days == round(2.5 * 2.5, 2)


def test_hard_shortens_and_lowers_ease():
    sch = SM2Scheduler()
    s1 = sch.review(make_state(), Rating.GOOD, NOW)
    s2 = sch.review(s1, Rating.HARD, NOW + timedelta(days=1))
    assert s2.interval_days == 1.2
    assert s2.ease_factor == 2.35


def test_again_resets_and_counts_lapse():
    sch = SM2Scheduler()
    s1 = sch.review(make_state(), Rating.GOOD, NOW)
    s2 = sch.review(s1, Rating.GOOD, NOW + timedelta(days=1))
    s3 = sch.review(s2, Rating.AGAIN, NOW + timedelta(days=10))
    assert s3.repetitions == 0
    assert s3.lapses == 1
    assert abs(s3.interval_days - RELEARN_INTERVAL_DAYS) < 1e-9
    assert s3.ease_factor == 2.3
    assert datetime.fromisoformat(s3.due_at) == NOW + timedelta(days=10, minutes=10)


def test_ease_has_floor():
    s = make_state(ease_factor=1.35, interval_days=10.0, repetitions=3)
    out = SM2Scheduler().review(s, Rating.HARD, NOW)
    assert out.ease_factor == MIN_EASE


def test_is_due():
    sch = SM2Scheduler()
    fresh = make_state()
    assert sch.is_due(fresh, NOW)
    reviewed = sch.review(fresh, Rating.GOOD, NOW)
    assert not sch.is_due(reviewed, NOW + timedelta(hours=12))
    assert sch.is_due(reviewed, NOW + timedelta(days=1))


def test_interval_capped_at_one_year():
    s = make_state(interval_days=400.0, repetitions=5)
    out = SM2Scheduler().review(s, Rating.GOOD, NOW)
    assert out.interval_days == 365.0
