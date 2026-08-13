"""The interstitial journal: HTMX HTML-fragment endpoints."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.note import InterstitialNote
from app.templating import templates

router = APIRouter()

PAGE_SIZE = 50

DbSession = Annotated[Session, Depends(get_db)]


def _day_label(day: date) -> str:
    """Human-readable date for a sticky day header (matches the Today header style)."""
    return f"{day:%A}, {day.day} {day:%B %Y}"


def _annotate_days(
    notes: list[InterstitialNote],
) -> list[tuple[InterstitialNote, str | None]]:
    """Pair each note with a day label, set only when the day changes from the previous note."""
    rows: list[tuple[InterstitialNote, str | None]] = []
    last_day: date | None = None
    for note in notes:
        day = note.created_at.date()
        rows.append((note, _day_label(day) if day != last_day else None))
        last_day = day
    return rows


def _fetch_page(db: Session, *, before: int | None, limit: int) -> tuple[list[InterstitialNote], bool]:
    """Return (notes, has_more) chronologically ascending for the page older than ``before``."""
    stmt = select(InterstitialNote).order_by(InterstitialNote.id.desc()).limit(limit + 1)
    if before is not None:
        stmt = stmt.where(InterstitialNote.id < before)
    rows = list(db.execute(stmt).scalars().all())
    has_more = len(rows) > limit
    rows = rows[:limit]
    rows.reverse()
    return rows, has_more


def _notes_context(db: Session, *, before: int | None, limit: int) -> dict[str, object]:
    notes, has_more = _fetch_page(db, before=before, limit=limit)
    return {
        "rows": _annotate_days(notes),
        "has_more": has_more,
        "oldest_id": notes[0].id if notes else None,
    }


@router.get("/journal", response_class=HTMLResponse)
def journal_page(request: Request, db: DbSession) -> HTMLResponse:
    """Render the Journal page: composer + the most recent page of notes."""
    try:
        context = _notes_context(db, before=None, limit=PAGE_SIZE)
    except SQLAlchemyError:
        return templates.TemplateResponse(
            request,
            "journal/index.html",
            {"page_title": "Journal", "active": "journal", "error": True, "disabled": True},
        )
    context.update({"page_title": "Journal", "active": "journal", "error": False})
    return templates.TemplateResponse(request, "journal/index.html", context)


@router.get("/journal/notes", response_class=HTMLResponse)
def journal_notes(
    request: Request,
    db: DbSession,
    before: Annotated[int | None, Query()] = None,
    limit: Annotated[int, Query(gt=0)] = PAGE_SIZE,
) -> HTMLResponse:
    """Return older note row partials for reverse infinite scroll (prepended above)."""
    context = _notes_context(db, before=before, limit=limit)
    return templates.TemplateResponse(request, "journal/_notes.html", context)


@router.post("/journal/notes", status_code=201, response_class=HTMLResponse)
def create_note(request: Request, db: DbSession, body: Annotated[str, Form()] = "") -> HTMLResponse:
    """Create a note. Success appends its row to #notes-list; invalid input retargets to the composer."""
    try:
        note = InterstitialNote(body=body)
    except ValueError as exc:
        composer_html = templates.get_template("journal/_composer.html").render(
            {"request": request, "form_error": str(exc), "body_value": body},
        )
        response = HTMLResponse(composer_html, status_code=422)
        response.headers["HX-Retarget"] = "#composer"
        response.headers["HX-Reswap"] = "outerHTML"
        return response

    last_note = db.execute(
        select(InterstitialNote).order_by(InterstitialNote.id.desc()).limit(1),
    ).scalar_one_or_none()
    last_day = last_note.created_at.date() if last_note else None

    db.add(note)
    db.commit()
    db.refresh(note)

    row_html = templates.get_template("journal/_note.html").render({"request": request, "note": note})
    if note.created_at.date() != last_day:
        divider_html = templates.get_template("journal/_day_divider.html").render(
            {"request": request, "day_label": _day_label(note.created_at.date())},
        )
        row_html = divider_html + row_html
    return HTMLResponse(row_html, status_code=201)


@router.put("/journal/notes/{note_id}", response_class=HTMLResponse)
def update_note(request: Request, db: DbSession, note_id: int, body: Annotated[str, Form()] = "") -> HTMLResponse:
    """Update a note's body, marking it edited. Invalid input re-renders the edit form."""
    note = db.get(InterstitialNote, note_id)
    if note is None:
        raise HTTPException(status_code=404)

    try:
        note.body = body
    except ValueError as exc:
        row_html = templates.get_template("journal/_note.html").render(
            {
                "request": request,
                "note": note,
                "editing": True,
                "form_error": str(exc),
                "body_value": body,
            },
        )
        return HTMLResponse(row_html, status_code=422)

    note.edited_at = datetime.now(UTC)
    db.commit()
    db.refresh(note)
    row_html = templates.get_template("journal/_note.html").render({"request": request, "note": note})
    return HTMLResponse(row_html)
