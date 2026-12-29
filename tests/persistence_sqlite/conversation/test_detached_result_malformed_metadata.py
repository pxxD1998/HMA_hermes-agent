"""A malformed display_metadata row must read as "no match", never fail the detached-result append.

append_completion_note and append_delegation_delivery match an earlier copy through json_extract on
messages.display_metadata. SQLite evaluates the expression on every candidate row, so one row whose
display_metadata is not valid JSON raised sqlite3.OperationalError and the result could never be
persisted (every retry hit the same row).
"""

from persistence.sqlite._holder import StoreHolder
from persistence.sqlite.conversation._store.detached_results import (
    append_completion_note,
    append_delegation_delivery,
)
from persistence.sqlite.conversation._store.messages import append_messages_batch
from persistence.sqlite.conversation._store.sessions import create_session


def _seed_with_malformed_metadata(path):
    db = StoreHolder(path)
    create_session(db, "s1", "cli")
    append_messages_batch(
        db,
        "s1",
        [
            {
                "role": "assistant",
                "content": "done",
                "timestamp": 1.0,
                "display_kind": "async_delegation_complete",
            }
        ],
    )

    def corrupt(conn):
        row = conn.execute("SELECT id FROM messages WHERE session_id='s1' LIMIT 1").fetchone()
        conn.execute("UPDATE messages SET display_metadata='{bad' WHERE id=?", (row[0],))

    db._execute_write(corrupt)
    return db


def test_detached_result_lookups_skip_a_malformed_display_metadata_row(tmp_path):
    db = _seed_with_malformed_metadata(tmp_path / "state.db")
    try:
        note = append_completion_note(db, "s1", "adm-1", "note", "completion_note", {})
        assert isinstance(note, int)
        delivery = append_delegation_delivery(db, "s1", "delegated", {"delegation_id": "d-1"})
        assert isinstance(delivery, int)
    finally:
        db.close()
