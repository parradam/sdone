# Architecture

## Pages

- `/` — Today (the app shell landing page)
- `/journal` — Interstitial journal (spec 003)

## Backend module layout

```md
backend/
  package.json           Tailwind CLI toolchain (build:css / watch:css)
  tailwind.config.js     fonts + colour tokens + template/JS content globs
  alembic/               Database migrations (env.py wired to Settings + Base.metadata)
    versions/            Migration revisions
  app/
    main.py              FastAPI app: /health (DB ping), /static mount, routers, handler + logging
    templating.py        shared Jinja2Templates instance + highlight_todo filter
    core/
      config.py          Settings (pydantic-settings) + cached get_settings()
      logging.py         configure_logging()
      errors.py          AppError + JSON error-envelope handler
    db/
      base.py            DeclarativeBase + constraint naming convention
      session.py         engine, SessionLocal, get_db dependency (pysqlite transaction fix, see below)
      types.py           UTCDateTime TypeDecorator (tz-aware datetimes over SQLite)
    models/
      note.py            InterstitialNote (id, body, created_at, edited_at)
    routers/
      pages.py           GET / — the app shell (Today)
      journal.py         Journal HTMX fragment endpoints (GET /journal, GET/POST/PUT /journal/notes...)
    templates/
      base.html          app shell layout (sidebar, header, footer; title/header/content blocks)
      pages/today.html   placeholder Today page
      journal/
        index.html       Journal page (extends base.html): notes list + composer
        _notes.html      a page of day-grouped rows + reverse-infinite-scroll sentinel
        _note.html       single note row (display + inline edit form)
        _note_edit.html  the inline edit form fragment, included by _note.html
        _day_divider.html  a sticky day header row, shared by _notes.html and create_note
        _composer.html   the new-note composer (live clock, validation error display)
    static/
      css/input.css      Tailwind entry (OKLCH tokens, quiet scrollbars, pulse/rise, reduced-motion,
                          note-row edit toggle, todo-flag highlight)
      app.css            built Tailwind output (gitignored; `npm run build:css`)
      js/htmx.min.js     vendored HTMX (pinned)
      js/journal.js      live composer clock, Enter-to-submit, scroll-position-stable reverse
                          infinite scroll, manual swap-in of 422 validation fragments (see below)
  tests/
    conftest.py          in-memory engine, transactional db_session, client fixtures
    test_health.py       /health 200 + 503 paths
    test_settings.py     settings defaults + env override
    test_pages.py        app shell render + static assets
    test_note_model.py   InterstitialNote validation/defaults
    test_highlight_todo.py  highlight_todo filter, table-driven
    test_journal_api.py  journal endpoints: composer, pagination, create/edit, empty/error states
```

Persistence is sync SQLAlchemy 2.0 over SQLite (see `DECISIONS.md`, ADR-001).
The shared error envelope is `{"error": {"code": ..., "message": ...}}`.

The frontend is server-rendered Jinja2 templates with HTMX for interactivity and
a compiled Tailwind CSS build (see `DECISIONS.md`, ADR-002).

### SQLite transaction isolation (pysqlite gotcha)

pysqlite's own implicit transaction handling conflicts with SQLAlchemy's
BEGIN/SAVEPOINT/ROLLBACK statements: without disabling it, a `ROLLBACK` can
silently fail to undo data inserted inside a released `SAVEPOINT`. Both the
production engine (`app/db/session.py`) and the test engine
(`tests/conftest.py`) disable `pysqlite`'s `isolation_level` and let
SQLAlchemy issue `BEGIN` explicitly. This only surfaced once spec 003 added
the first write path (`InterstitialNote`) — earlier read-only routes never
exercised the transactional `db_session` fixture's rollback.

### htmx 422 fragments require a manual swap

htmx's default `htmx:responseError` handling does not swap in the response
body for 4xx/5xx statuses, even when `HX-Retarget`/`HX-Reswap` headers are
present — it only fires the error event. The journal's inline-validation
responses (composer, edit form) are deliberate HTML fragments, not protocol
failures, so `static/js/journal.js` listens for `htmx:responseError` and
finishes the swap itself via `htmx.swap()`, using the target htmx already
resolved (respecting `HX-Retarget`) and the `HX-Reswap` header for the swap
style.

### Note timestamps: UTC storage, local-time display

`InterstitialNote.created_at` is stored and rendered server-side in UTC (see
`UTCDateTime` above) — but the composer's live clock preview uses the
browser's local time. Left alone, the two disagree by the UTC offset. Each
note row carries `data-local-time="<ISO 8601 UTC>"`; `journal.js` rewrites the
displayed `HH:MM` to local time on load and after every htmx swap (new note,
edit, pagination), using the same `toLocaleTimeString` clock as the composer.
The sticky day-header grouping is still computed server-side from the UTC
date, so it can still disagree with the user's local day boundary — full
timezone support is deferred to the auth spec (see spec 003, Open questions).

## Status

Setup, app shell (spec 004), interstitial journal (spec 003).
