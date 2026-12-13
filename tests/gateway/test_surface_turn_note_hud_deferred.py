"""The HUD surface note on the gateway path must count the deferred desktop tools (#169310).

Tool search defers the desktop tools by default, so they are absent from ``valid_tool_names`` and
only reachable through the ``tool_call`` bridge. The TUI path learned this in #127701; the gateway
path (Desktop turns, managed workers) kept passing the direct names only, so ``hud_surface_note``
withheld the whole note and the model never learned the message came from the floating HUD.
"""

from types import SimpleNamespace

from agent import tool_executor
from agent.prompt_builder import hud_surface_note
from gateway import session_surface


def _agent(names=("tool_call",)):
    return SimpleNamespace(valid_tool_names=set(names))


def _note(monkeypatch, deferred, valid=("tool_call",)):
    monkeypatch.setattr(tool_executor, "_tool_search_scoped_names", lambda agent: frozenset(deferred))
    with session_surface.surface_turn_scope({"surface": "hud"}):
        return session_surface.surface_turn_note(_agent(valid))


def test_deferred_desktop_tools_reach_the_hud_note(monkeypatch):
    deferred = {"read_window_below", "computer_use"}
    note = _note(monkeypatch, deferred)

    assert note == hud_surface_note({"tool_call"}, deferred)
    assert "HUD mode" in note
    # Naming the bridge matters: a direct call to a deferred tool is rejected as unknown.
    assert "tool_call" in note


def test_without_the_deferred_names_the_note_stays_withheld(monkeypatch):
    assert _note(monkeypatch, set()) == ""


def test_a_plain_app_window_turn_is_unchanged(monkeypatch):
    monkeypatch.setattr(tool_executor, "_tool_search_scoped_names", lambda agent: frozenset({"read_window_below"}))
    with session_surface.surface_turn_scope({"surface": None}):
        assert session_surface.surface_turn_note(_agent()) == ""
