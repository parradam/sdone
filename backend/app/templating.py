"""Shared Jinja2 templating configuration.

Feature specs extend the environment on this instance (e.g. spec 003 registers
the ``highlight_todo`` filter).
"""

import re
from pathlib import Path

from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

_TODO_RE = re.compile(r"\btodo\b", re.IGNORECASE)


def highlight_todo(value: str) -> Markup:
    """Escape ``value`` and wrap standalone ``todo``/``TODO`` in a highlight span."""
    escaped = str(escape(value))
    highlighted = _TODO_RE.sub(lambda m: f'<mark class="todo-flag">{m.group(0)}</mark>', escaped)
    return Markup(highlighted)  # noqa: S704


templates.env.filters["highlight_todo"] = highlight_todo
