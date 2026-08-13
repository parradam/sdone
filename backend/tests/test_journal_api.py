"""Integration tests for the interstitial journal HTMX endpoints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_db
from app.main import app
from app.models.note import InterstitialNote

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session


def _add_notes(db_session: Session, bodies: list[str]) -> list[InterstitialNote]:
    notes = [InterstitialNote(body=body) for body in bodies]
    db_session.add_all(notes)
    db_session.commit()
    for note in notes:
        db_session.refresh(note)
    return notes


def test_journal_page_renders_composer(client: TestClient) -> None:
    response = client.get("/journal")
    assert response.status_code == HTTPStatus.OK
    assert 'id="composer"' in response.text


def test_journal_page_empty_state_shows_composer_only(client: TestClient) -> None:
    response = client.get("/journal")
    assert response.status_code == HTTPStatus.OK
    assert 'id="composer"' in response.text
    assert "note-row" not in response.text


def test_post_creates_note_and_returns_row_partial(client: TestClient, db_session: Session) -> None:
    response = client.post("/journal/notes", data={"body": "first note"})
    assert response.status_code == HTTPStatus.CREATED
    assert "first note" in response.text
    assert db_session.query(InterstitialNote).count() == 1


def test_post_creates_note_includes_day_divider_when_day_has_changed(
    client: TestClient,
    db_session: Session,
) -> None:
    """A note posted on a new calendar day must carry its own day divider immediately, not just after a refresh."""
    yesterday = InterstitialNote(body="yesterday's note")
    yesterday.created_at = datetime.now(UTC) - timedelta(days=1)
    db_session.add(yesterday)
    db_session.commit()

    response = client.post("/journal/notes", data={"body": "today's note"})

    assert response.status_code == HTTPStatus.CREATED
    assert "day-divider" in response.text


def test_post_creates_note_omits_day_divider_when_day_is_unchanged(
    client: TestClient,
    db_session: Session,
) -> None:
    _add_notes(db_session, ["earlier note today"])

    response = client.post("/journal/notes", data={"body": "another note today"})

    assert response.status_code == HTTPStatus.CREATED
    assert "day-divider" not in response.text


def test_post_empty_body_returns_422_and_creates_no_note(client: TestClient, db_session: Session) -> None:
    response = client.post("/journal/notes", data={"body": "   "})
    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert 'id="composer"' in response.text
    assert db_session.query(InterstitialNote).count() == 0


def test_post_blank_body_returns_composer_partial_not_raw_validation_json(
    client: TestClient,
    db_session: Session,
) -> None:
    """A blank form field (Starlette drops it, making ``body`` look missing) must still 422 as HTML."""
    response = client.post("/journal/notes", data={"body": ""})
    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert 'id="composer"' in response.text
    assert response.headers["content-type"].startswith("text/html")
    assert db_session.query(InterstitialNote).count() == 0


def test_pagination_returns_only_older_notes_in_order(client: TestClient, db_session: Session) -> None:
    notes = _add_notes(db_session, [f"note {i}" for i in range(5)])
    response = client.get(f"/journal/notes?before={notes[3].id}&limit=2")
    assert response.status_code == HTTPStatus.OK
    text = response.text
    assert text.index("note 1") < text.index("note 2")
    assert "note 0" not in text
    assert "note 3" not in text
    assert "note 4" not in text


def test_put_updates_body_and_marks_edited(client: TestClient, db_session: Session) -> None:
    [note] = _add_notes(db_session, ["original body"])
    response = client.put(f"/journal/notes/{note.id}", data={"body": "updated body"})
    assert response.status_code == HTTPStatus.OK
    assert "updated body" in response.text
    assert "edited" in response.text.lower()
    db_session.refresh(note)
    assert note.edited_at is not None


def test_put_missing_note_returns_404(client: TestClient) -> None:
    response = client.put("/journal/notes/999", data={"body": "x"})
    assert response.status_code == HTTPStatus.NOT_FOUND


def test_put_empty_body_returns_422_with_inline_error(client: TestClient, db_session: Session) -> None:
    [note] = _add_notes(db_session, ["original body"])
    response = client.put(f"/journal/notes/{note.id}", data={"body": "   "})
    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert "original body" in response.text
    db_session.refresh(note)
    assert note.edited_at is None


def test_journal_page_db_error_shows_polite_message_and_disables_composer(client: TestClient) -> None:
    class BrokenSession:
        def execute(self, *_args: object, **_kwargs: object) -> object:
            raise SQLAlchemyError

        def close(self) -> None:
            pass

    def broken_get_db() -> Iterator[object]:
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_get_db

    response = client.get("/journal")

    assert response.status_code == HTTPStatus.OK
    assert "disabled" in response.text
    assert "note-row" not in response.text
