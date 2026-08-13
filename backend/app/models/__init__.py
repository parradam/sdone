"""ORM models. Import each module here so Alembic autogenerate sees it."""

from app.models.note import InterstitialNote

__all__ = ["InterstitialNote"]
