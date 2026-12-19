# Riwayat chat di SQLite
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

logger = logging.getLogger("savena.history")
FIELDS = ("session_id", "message", "answer", "status", "intent", "confidence", "provider")


class HistoryService:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS chat_history ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, "
                "session_id TEXT, message TEXT, answer TEXT, status TEXT, intent TEXT, confidence REAL, provider TEXT)"
            )

    def _connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def save(self, **row):
        """Gagal menyimpan tidak boleh menggagalkan jawaban ke pelanggan."""
        try:
            with closing(self._connect()) as db, db:
                db.execute(
                    f"INSERT INTO chat_history ({','.join(FIELDS)}) VALUES ({','.join('?' * len(FIELDS))})",
                    [row.get(f) for f in FIELDS],
                )
        except sqlite3.Error:
            logger.exception("Riwayat gagal disimpan")

    def list(self, session_id: str, limit: int = 50):
        with closing(self._connect()) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT * FROM chat_history WHERE session_id=? ORDER BY id DESC LIMIT ?", (session_id, limit)
            ).fetchall()
        return [dict(r) for r in reversed(rows)]
