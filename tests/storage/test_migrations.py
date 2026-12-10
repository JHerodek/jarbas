import sqlite3
from pathlib import Path

from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database, discover_migrations

APP_TABLES = {"conversations", "messages"}


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {name for (name,) in rows} - {"schema_version", "sqlite_sequence"}


def test_discovers_numbered_migrations_in_order() -> None:
    versions = [m.version for m in discover_migrations()]

    assert versions == sorted(versions)
    assert versions[0] == 1


def test_upgrade_then_downgrade_all_then_upgrade_again(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()

    assert db.upgrade(conn) == discover_migrations()[-1].version
    assert _tables(conn) >= APP_TABLES

    assert db.downgrade(conn, target=0) == 0
    assert _tables(conn) == set()

    db.upgrade(conn)
    assert _tables(conn) >= APP_TABLES
    conn.close()


def test_chat_message_is_saved_in_database(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    repo = ChatRepository(conn)

    conversation = repo.create_conversation("oi")
    repo.add_message(conversation, "user", "oi")
    repo.add_message(conversation, "assistant", "Boa noite, senhor.")

    assert repo.messages(conversation) == [("user", "oi"), ("assistant", "Boa noite, senhor.")]
    conn.close()


def test_deleting_conversation_removes_its_messages(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    repo = ChatRepository(conn)
    conversation = repo.create_conversation("teste")
    repo.add_message(conversation, "user", "oi")

    conn.execute("DELETE FROM conversations WHERE id = ?", (conversation,))

    assert conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
    conn.close()
