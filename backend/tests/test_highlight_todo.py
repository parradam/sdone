"""Table-driven unit tests for the highlight_todo Jinja filter."""

from __future__ import annotations

import pytest
from markupsafe import Markup

from app.templating import highlight_todo

CASES = [
    ("todo: buy milk", '<mark class="todo-flag">todo</mark>: buy milk'),
    ("TODO check this", '<mark class="todo-flag">TODO</mark> check this'),
    ("todos are not the same word", "todos are not the same word"),
    ("a todolist is not a match", "a todolist is not a match"),
    ("remember the todo mid sentence please", 'remember the <mark class="todo-flag">todo</mark> mid sentence please'),
    ("nothing to flag here", "nothing to flag here"),
]


@pytest.mark.parametrize(("body", "expected"), CASES)
def test_highlight_todo(body: str, expected: str) -> None:
    assert str(highlight_todo(body)) == expected


def test_highlight_todo_escapes_html() -> None:
    result = highlight_todo("<script>alert('x')</script> todo")
    assert "<script>" not in str(result)
    assert "&lt;script&gt;" in str(result)
    assert '<mark class="todo-flag">todo</mark>' in str(result)


def test_highlight_todo_returns_markup() -> None:
    assert isinstance(highlight_todo("todo"), Markup)
