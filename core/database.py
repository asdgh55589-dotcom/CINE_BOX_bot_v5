"""
CINE BOX – Database Module (Optional)
Provides an async SQLite layer for persisting user preferences and search history.
Currently implemented as a lightweight stub that can be activated by setting
USE_DATABASE=true in the environment.
"""

import os
import aiosqlite
from typing import Optional, List, Dict, Any

from core.logger import get_logger

logger = get_logger(__name__)

_USE_DB = os.getenv("USE_DATABASE", "false").lower() == "true"
_DB_PATH = os.getenv("DB_PATH", "cine_box.db")


class Database:
    """
    Async SQLite wrapper.

    Tables:
        users        – Telegram user metadata.
        search_log   – Records of every search query.
    """

    def __init__(self, path: str = _DB_PATH) -> None:
        self._path = path
        self._conn: Optional[aiosqlite.Connection] = None

    # ─── Lifecycle ────────────────────────────────────────────────────────────

    async def connect(self) -> None:
        """Open the database connection and create tables if needed."""
        try:
            self._conn = await aiosqlite.connect(self._path)
            self._conn.row_factory = aiosqlite.Row
            await self._create_tables()
            logger.info("Database connected: %s", self._path)
        except Exception as exc:
            logger.error("Failed to connect to database: %s", exc)
            self._conn = None

    async def disconnect(self) -> None:
        """Close the database connection gracefully."""
        if self._conn:
            try:
                await self._conn.close()
                logger.info("Database disconnected.")
            except Exception as exc:
                logger.error("Error closing database: %s", exc)

    async def _create_tables(self) -> None:
        """Initialize schema."""
        if not self._conn:
            return
        await self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                first_name  TEXT,
                last_name   TEXT,
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                last_seen   DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS search_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                section     TEXT NOT NULL,
                query       TEXT NOT NULL,
                results     INTEGER DEFAULT 0,
                searched_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );
            """
        )
        await self._conn.commit()

    # ─── User operations ──────────────────────────────────────────────────────

    async def upsert_user(
        self,
        user_id: int,
        username: Optional[str],
        first_name: Optional[str],
        last_name: Optional[str],
    ) -> None:
        """Insert or update a user record."""
        if not self._conn:
            return
        try:
            await self._conn.execute(
                """
                INSERT INTO users (user_id, username, first_name, last_name)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username   = excluded.username,
                    first_name = excluded.first_name,
                    last_name  = excluded.last_name,
                    last_seen  = CURRENT_TIMESTAMP
                """,
                (user_id, username, first_name, last_name),
            )
            await self._conn.commit()
        except Exception as exc:
            logger.error("upsert_user error for user_id=%d: %s", user_id, exc)

    # ─── Search log ───────────────────────────────────────────────────────────

    async def log_search(
        self,
        user_id: int,
        section: str,
        query: str,
        results: int = 0,
    ) -> None:
        """Append a search record to the log."""
        if not self._conn:
            return
        try:
            await self._conn.execute(
                """
                INSERT INTO search_log (user_id, section, query, results)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, section, query, results),
            )
            await self._conn.commit()
        except Exception as exc:
            logger.error("log_search error: %s", exc)

    async def get_top_searches(
        self,
        section: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Return the most frequent search queries (optionally filtered by section)."""
        if not self._conn:
            return []
        try:
            if section:
                cursor = await self._conn.execute(
                    """
                    SELECT query, COUNT(*) as count
                    FROM search_log
                    WHERE section = ?
                    GROUP BY query
                    ORDER BY count DESC
                    LIMIT ?
                    """,
                    (section, limit),
                )
            else:
                cursor = await self._conn.execute(
                    """
                    SELECT query, COUNT(*) as count
                    FROM search_log
                    GROUP BY query
                    ORDER BY count DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception as exc:
            logger.error("get_top_searches error: %s", exc)
            return []


# ─── Singleton ────────────────────────────────────────────────────────────────

db = Database() if _USE_DB else None  # type: ignore[assignment]
