from pathlib import Path

from jarbas.storage.db import Database
from jarbas.storage.settings_repository import GEMINI_API_KEY, SettingsRepository


def test_chave_guardada_no_banco_e_substituida(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    repo = SettingsRepository(conn)

    assert repo.get(GEMINI_API_KEY) is None
    repo.set(GEMINI_API_KEY, "primeira")
    repo.set(GEMINI_API_KEY, "segunda")

    assert repo.get(GEMINI_API_KEY) == "segunda"
    repo.delete(GEMINI_API_KEY)
    assert repo.get(GEMINI_API_KEY) is None
    conn.close()
