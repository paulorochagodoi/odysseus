"""Microsoft To Do write-back, hooked to the note table instead of its routes.

A note that is a task has to reach To Do whichever door it was written
through: the notes routes, the agent's notes tool, a version restore, an agent
undo, the CLI. Those paths are many, and the routes commit through leases,
retries and compare-and-swap guards, so wiring each one individually leaves
holes. Hooking the session sees them all.

* `before_flush` marks a changed task note with `todo_sync_pending` in the
  same transaction as the edit — a crash between the commit and the push still
  leaves the retry marker — and leaves a delete tombstone for a note that is
  about to be deleted, since the row (and its remote ids) is gone afterwards.
* `after_commit` hands the pushes to a daemon thread. Local SQLite stays
  authoritative: a push that fails only leaves the marker for the next sync.

The sync's own sessions set `info["mstodo_internal"]` so that what it pulls
(or prunes) is not echoed back as a local edit.
"""

from __future__ import annotations

import logging
import threading

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

INTERNAL_FLAG = "mstodo_internal"
_QUEUE_KEY = "mstodo_pushes"

# The fields To Do can represent. Anything else (colour, order, the agent's
# bookkeeping, the sync's own columns) is local and never triggers a push.
_SYNCED_FIELDS = ("title", "content", "items", "label", "pinned", "archived", "due_date", "repeat")

_installed = False


def internal_session(session):
    """Mark a session as the sync's own, so its writes are not pushed back."""
    session.info[INTERNAL_FLAG] = True
    return session


def _should_sync(note) -> bool:
    try:
        from src.msgraph_todo import note_should_sync

        return note_should_sync(note)
    except Exception:
        return False


def _changed(note) -> bool:
    state = inspect(note)
    return any(state.attrs[name].history.has_changes() for name in _SYNCED_FIELDS)


def _queue(session, owner, note_id: str, action: str) -> None:
    session.info.setdefault(_QUEUE_KEY, []).append((owner or "", note_id, action))


def mark_cas_update(session, note, changes: dict) -> None:
    """The write-back for an edit written by `core.note_writes.commit_if_unchanged`.

    That compare-and-swap writes by Core UPDATE from the note's attribute
    history, so `before_flush` never runs for it. `changes` is the column
    dict about to be written; the pending marker is added to it, and the push
    is queued for the commit that follows (a lost swap rolls it back).
    """
    if session.info.get(INTERNAL_FLAG):
        return
    if not any(name in changes for name in _SYNCED_FIELDS) or not _should_sync(note):
        return
    action = "update" if note.remote_id else "create"
    changes["todo_sync_pending"] = action
    _queue(session, note.owner, note.id, action)


def _before_flush(session, flush_context, instances) -> None:
    if session.info.get(INTERNAL_FLAG):
        return
    from core.database import MsTodoDeletedNote, Note

    for obj in list(session.new):
        if isinstance(obj, Note) and _should_sync(obj):
            obj.todo_sync_pending = "update" if obj.remote_id else "create"
            _queue(session, obj.owner, obj.id, "update" if obj.remote_id else "create")
    for obj in list(session.dirty):
        if not isinstance(obj, Note) or not session.is_modified(obj):
            continue
        if not _changed(obj) or not _should_sync(obj):
            continue
        obj.todo_sync_pending = "update" if obj.remote_id else "create"
        _queue(session, obj.owner, obj.id, "update" if obj.remote_id else "create")
    for obj in list(session.deleted):
        if not isinstance(obj, Note) or not (obj.remote_id and obj.remote_list_id):
            continue
        session.merge(MsTodoDeletedNote(
            id=obj.id,
            owner=obj.owner,
            remote_id=obj.remote_id,
            remote_list_id=obj.remote_list_id,
            account_id=obj.todo_account_id,
            title=obj.title,
        ))
        _queue(session, obj.owner, obj.id, "delete")


def _run_pushes(pushes) -> None:
    try:
        from src.msgraph_todo import push_note_blocking
    except Exception:
        return
    for owner, note_id, action in pushes:
        try:
            push_note_blocking(owner, note_id, action)
        except Exception:
            logger.warning("Microsoft To Do %s push crashed for note=%s", action, note_id, exc_info=True)


def _dispatch(pushes) -> None:
    """Run the pushes off the request path. Tests replace this to observe them."""
    threading.Thread(
        target=_run_pushes, args=(pushes,), name="mstodo-writeback", daemon=True,
    ).start()


def _after_commit(session) -> None:
    pushes = session.info.pop(_QUEUE_KEY, None)
    if not pushes:
        return
    # De-duplicate: several flushes in one transaction push a note once, and a
    # delete supersedes any earlier create/update of the same note.
    final: dict = {}
    for owner, note_id, action in pushes:
        final[(owner, note_id)] = action
    _dispatch([(o, n, a) for (o, n), a in final.items()])


def _after_rollback(session) -> None:
    session.info.pop(_QUEUE_KEY, None)


def install() -> None:
    """Register the listeners once, on every Session."""
    global _installed
    if _installed:
        return
    _installed = True
    event.listen(Session, "before_flush", _before_flush)
    event.listen(Session, "after_commit", _after_commit)
    event.listen(Session, "after_soft_rollback", lambda session, previous: _after_rollback(session))
