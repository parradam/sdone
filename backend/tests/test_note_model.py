"""Unit tests for the InterstitialNote model."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from app.models.note import MAX_BODY_LENGTH, InterstitialNote

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def test_created_at_is_set_and_timezone_aware(db_session: Session) -> None:
    note = InterstitialNote(body="hello")
    db_session.add(note)
    db_session.commit()
    db_session.refresh(note)

    assert note.created_at is not None
    assert note.created_at.tzinfo is not None


def test_edited_at_defaults_to_none(db_session: Session) -> None:
    note = InterstitialNote(body="hello")
    db_session.add(note)
    db_session.commit()
    db_session.refresh(note)

    assert note.edited_at is None


def test_body_is_trimmed() -> None:
    note = InterstitialNote(body="  hello there  ")
    assert note.body == "hello there"


def test_empty_body_is_rejected() -> None:
    with pytest.raises(ValueError, match="empty"):
        InterstitialNote(body="   ")


def test_body_over_max_length_is_rejected() -> None:
    with pytest.raises(ValueError, match="exceeds"):
        InterstitialNote(body="x" * (MAX_BODY_LENGTH + 1))


def test_body_at_max_length_is_accepted() -> None:
    note = InterstitialNote(body="x" * MAX_BODY_LENGTH)
    assert len(note.body) == MAX_BODY_LENGTH
