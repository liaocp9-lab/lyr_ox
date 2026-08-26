from pathlib import Path

import pytest

from vocab.repository import SQLiteRepository
from vocab.service import StudyService

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seeds" / "cet4_core.json"


@pytest.fixture
def service(tmp_path):
    return StudyService(SQLiteRepository(str(tmp_path / "test.db")))


def test_import_and_study_loop(service):
    user = service.create_user("tester")
    deck, n = service.import_deck_file(str(SEED))
    assert n >= 15

    items = service.start_session(user.id, deck.id, size=10, new_limit=5)
    assert len(items) == 5
    assert all(i.state is None for i in items)

    card = items[0].card
    state = service.submit_answer(user.id, card.id, 2, 1200)
    assert state.repetitions == 1

    stored = service.repo.get_state(user.id, card.id)
    assert stored is not None and stored.repetitions == 1

    again = service.start_session(user.id, deck.id, size=20, new_limit=5)
    ids = {i.card.id for i in again}
    assert card.id not in ids

    stats = service.get_stats(user.id)
    assert stats["total_reviews"] == 1
    assert stats["today_reviews"] == 1
    assert stats["retention"] == 1.0
    assert len(stats["daily"]) == 14


def test_forgotten_card_returns_when_due(service):
    user = service.create_user("tester")
    deck, _ = service.import_deck_file(str(SEED))

    first = service.start_session(user.id, deck.id, size=10, new_limit=5)
    card = first[0].card
    service.submit_answer(user.id, card.id, 0)

    second = service.start_session(user.id, deck.id, size=20, new_limit=5)
    assert card.id not in {i.card.id for i in second}

    state = service.repo.get_state(user.id, card.id)
    state.due_at = "2000-01-01T00:00:00"
    service.repo.save_state(state)

    third = service.start_session(user.id, deck.id, size=20, new_limit=5)
    assert third[0].card.id == card.id


def test_duplicate_deck_name_rejected(service):
    service.create_user("a")
    service.import_deck_file(str(SEED))
    with pytest.raises(ValueError):
        service.import_deck_file(str(SEED))


def test_importer_validates_shape(service):
    from vocab.importer import parse_deck_data

    with pytest.raises(ValueError):
        parse_deck_data({"cards": []})
    with pytest.raises(ValueError):
        parse_deck_data({"name": "x", "cards": []})
    deck, cards = parse_deck_data({"name": "y", "cards": [{"word": "hi"}, {"word": ""}, {"word": "hi"}]})
    assert len(cards) == 1


def test_delete_user_cleans_data(service):
    user = service.create_user("x")
    deck, _ = service.import_deck_file(str(SEED))
    item = service.start_session(user.id, deck.id)[0]
    service.submit_answer(user.id, item.card.id, 2)

    service.delete_user(user.id)
    assert service.repo.get_state(user.id, item.card.id) is None
    assert service.repo.count_logs(user.id) == 0
    assert service.repo.list_users() == []


def test_daily_new_limit_setting(service):
    user = service.create_user("cfg")
    assert user.daily_new_limit == 5
    deck, n = service.import_deck_file(str(SEED))
    assert n >= 15

    items = service.start_session(user.id, deck.id, size=20, new_limit=user.daily_new_limit)
    assert len(items) == 5

    service.update_user_settings(user.id, 12)
    fresh = service.get_user(user.id)
    assert fresh.daily_new_limit == 12

    items2 = service.start_session(user.id, deck.id, size=20, new_limit=fresh.daily_new_limit)
    assert len(items2) == min(12, n)


def test_legacy_users_table_migrated(tmp_path):
    import sqlite3

    from vocab.repository import SQLiteRepository

    db = tmp_path / "legacy.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        "CREATE TABLE users (id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL);"
        "INSERT INTO users VALUES ('u1', 'old', '2026-01-01T00:00:00');"
    )
    conn.commit()
    conn.close()

    repo = SQLiteRepository(str(db))
    user = repo.get_user("u1")
    assert user is not None and user.daily_new_limit == 5
