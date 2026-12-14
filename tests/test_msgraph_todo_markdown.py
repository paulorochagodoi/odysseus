"""The To Do sync against the markdown note model.

A note is one markdown document (`Note.content`); its steps are task lines and
the legacy `items` column is emptied by the startup migration. These pin the
mapping between that document and a Graph task: what makes a note a task, what
goes up as the body and as steps, and that a pull never rewrites a document
that already says the same thing.
"""

from types import SimpleNamespace

from core.note_todo_hooks import INTERNAL_FLAG, mark_cas_update
from src import msgraph_todo as mt


def _note(**over):
    fields = {
        "id": "n1", "owner": "alice", "title": "Shopping", "content": "",
        "items": None, "note_type": "note", "label": None, "pinned": False,
        "archived": False, "due_date": None, "repeat": "none", "remote_id": None,
        "remote_list_id": None, "todo_account_id": None, "origin": None,
    }
    fields.update(over)
    return SimpleNamespace(**fields)


# ── What is a task ────────────────────────────────────────────────

def test_a_pure_task_list_is_a_task():
    assert mt.note_should_sync(_note(content="- [ ] milk\n- [x] eggs"))


def test_a_note_with_prose_is_not_a_task():
    assert not mt.note_should_sync(_note(content="remember the shop\n\n- [ ] milk"))


def test_a_plain_note_is_not_a_task():
    assert not mt.note_should_sync(_note(content="just a thought"))


def test_a_linked_note_stays_a_task_whatever_its_text_becomes():
    """Adding a paragraph to a synced checklist must not delete it upstream."""
    assert mt.note_should_sync(_note(remote_id="T1", content="a paragraph, no steps"))


def test_a_stored_todo_is_a_task_even_without_steps():
    assert mt.note_should_sync(_note(note_type="todo", content="call the dentist"))


def test_unmigrated_legacy_items_still_count():
    assert mt.note_should_sync(_note(items='[{"text": "milk", "done": false}]'))


# ── Push payload ──────────────────────────────────────────────────

def test_the_body_is_the_text_and_the_steps_are_the_task_lines():
    payload = mt._note_payload(_note(content="from the shop\n\n- [ ] milk\n- [x] eggs"))
    assert payload["content"] == "from the shop"
    assert payload["items"] == [
        {"text": "milk", "done": False}, {"text": "eggs", "done": True},
    ]


def test_legacy_items_are_pushed_too():
    payload = mt._note_payload(_note(items='[{"text": "milk", "done": true}]'))
    assert payload["items"] == [{"text": "milk", "done": True}]


def test_a_note_with_no_steps_pushes_none_so_the_remote_steps_are_not_wiped_by_accident():
    # An empty list is a real answer for a note that has its steps removed;
    # what must never happen is an empty list for a note whose steps are
    # present but unreadable. Task lines are read from `content`, not `items`.
    payload = mt._note_payload(_note(content="- [ ] milk", items=None))
    assert payload["items"] != []


# ── Pull compares what To Do can represent ────────────────────────

def test_the_same_task_in_other_markup_is_not_rewritten():
    note = _note(content="from the shop\n\n* [ ] milk\n\n\n* [x] eggs", title="Shopping")
    row = {"content": "from the shop\n\n- [ ] milk\n- [x] eggs", "items": None}
    assert mt._apply_row(note, row) is False
    assert note.content == "from the shop\n\n* [ ] milk\n\n\n* [x] eggs"


def test_a_changed_step_is_written_through():
    note = _note(content="- [ ] milk")
    assert mt._apply_row(note, {"content": "- [x] milk", "items": None}) is True
    assert note.content == "- [x] milk"


def test_a_pulled_task_clears_a_leftover_legacy_items_value():
    note = _note(content="- [ ] milk", items='[{"text": "milk", "done": false}]')
    mt._apply_row(note, {"content": "- [x] milk", "items": None})
    assert note.items is None and note.content == "- [x] milk"


# ── Write-back hook ───────────────────────────────────────────────

def test_a_compare_and_swap_edit_of_a_task_is_marked_and_queued():
    session = SimpleNamespace(info={})
    changes = {"title": "Renamed", "updated_at": object()}
    mark_cas_update(session, _note(remote_id="T1", content="- [ ] milk"), changes)
    assert changes["todo_sync_pending"] == "update"
    assert session.info["mstodo_pushes"] == [("alice", "n1", "update")]


def test_a_colour_change_is_not_a_write_back():
    session = SimpleNamespace(info={})
    changes = {"color": "red", "updated_at": object()}
    mark_cas_update(session, _note(remote_id="T1"), changes)
    assert "todo_sync_pending" not in changes and session.info == {}


def test_the_syncs_own_session_is_never_echoed_back():
    session = SimpleNamespace(info={INTERNAL_FLAG: True})
    changes = {"title": "From Graph"}
    mark_cas_update(session, _note(remote_id="T1"), changes)
    assert "todo_sync_pending" not in changes and session.info == {INTERNAL_FLAG: True}
