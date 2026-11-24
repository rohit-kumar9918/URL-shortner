"""Data access layer. The ONLY file that knows SQL exists."""
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS urls (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    code         TEXT UNIQUE,
    original_url TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    expires_at   TEXT,
    click_count  INTEGER NOT NULL DEFAULT 0
);
"""


class CodeAlreadyExists(Exception):
    """Raised when a short code is already used by another row."""


class UrlRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path
        with self._connection() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # rows behave like dicts
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def insert(self, original_url, code, created_at, expires_at) -> int:
        """Insert a row and return its auto-generated id. code may be None."""
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    "INSERT INTO urls (code, original_url, created_at, expires_at) "
                    "VALUES (?, ?, ?, ?)",
                    (code, original_url, created_at, expires_at),
                )
            except sqlite3.IntegrityError:
                raise CodeAlreadyExists(code)
            return cursor.lastrowid

    def set_code(self, row_id: int, code: str) -> None:
        with self._connection() as conn:
            try:
                conn.execute("UPDATE urls SET code = ? WHERE id = ?", (code, row_id))
            except sqlite3.IntegrityError:
                raise CodeAlreadyExists(code)

    def delete(self, row_id: int) -> None:
        with self._connection() as conn:
            conn.execute("DELETE FROM urls WHERE id = ?", (row_id,))

    def find_by_code(self, code: str):
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM urls WHERE code = ?", (code,)).fetchone()
            return dict(row) if row else None

    def increment_clicks(self, code: str) -> None:
        # Atomic: the database does the +1, so two simultaneous clicks are both counted.
        with self._connection() as conn:
            conn.execute(
                "UPDATE urls SET click_count = click_count + 1 WHERE code = ?", (code,)
            )
