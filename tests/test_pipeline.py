import sqlite3

from matchday import db
from matchday.models import PLATFORMS, CaptionDraft, Match, Platform
from matchday.pipeline import MAX_ATTEMPTS, caption_with_retries, load_matches
from matchday.writers import MockWriter


def make_match(match_id: str = "m001") -> Match:
    return Match(
        match_id=match_id, competition="Eredivisie",
        home_team="Ajax", away_team="PSV",
        home_score=2, away_score=1,
    )


def memory_db() -> sqlite3.Connection:
    return db.connect(":memory:")


class AlwaysWrongWriter:
    """A writer that never learns: the score is always swapped."""

    def write(self, match: Match, platform: Platform, feedback: list[str]) -> CaptionDraft:
        return CaptionDraft(caption="Ajax 1-2 PSV", hashtags=["#Ajax"])


def test_feedback_loop_fixes_a_wrong_first_try():
    conn = memory_db()
    # MockWriter swaps the score on the first try for odd match ids
    draft, results, attempts = caption_with_retries(conn, MockWriter(), make_match("m001"), PLATFORMS["x"], set())
    assert attempts == 2
    assert all(r.passed for r in results)
    assert "2-1" in draft.caption


def test_good_first_try_needs_one_attempt():
    conn = memory_db()
    _, results, attempts = caption_with_retries(conn, MockWriter(), make_match("m002"), PLATFORMS["x"], set())
    assert attempts == 1
    assert all(r.passed for r in results)


def test_gives_up_after_max_attempts():
    conn = memory_db()
    _, results, attempts = caption_with_retries(conn, AlwaysWrongWriter(), make_match(), PLATFORMS["x"], set())
    assert attempts == MAX_ATTEMPTS
    assert not all(r.passed for r in results)


def test_every_attempt_is_saved():
    conn = memory_db()
    caption_with_retries(conn, AlwaysWrongWriter(), make_match(), PLATFORMS["x"], set())
    rows = conn.execute("SELECT attempt, passed FROM captions ORDER BY attempt").fetchall()
    assert rows == [(1, 0), (2, 0), (3, 0)]
    checks_per_attempt = conn.execute("SELECT COUNT(*) FROM checks").fetchone()[0] // MAX_ATTEMPTS
    assert checks_per_attempt == 6


def test_sample_data_loads():
    matches = load_matches("data/matches.json")
    assert len(matches) == 5
