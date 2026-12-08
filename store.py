"""Storage layer: SQLite persistence for dedup and briefing history."""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from sources import Item


DB_PATH = Path(__file__).parent / "state" / "briefing.db"


def _get_conn() -> sqlite3.Connection:
    """Get or create database connection with tables initialized."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS seen_items (
            source        TEXT NOT NULL,
            item_id       TEXT NOT NULL,
            title         TEXT,
            url           TEXT,
            first_seen_at TEXT NOT NULL,
            briefing_date TEXT,
            PRIMARY KEY (source, item_id)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_seen_first_seen 
        ON seen_items(first_seen_at)
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS briefings (
            briefing_date TEXT PRIMARY KEY,
            generated_at  TEXT NOT NULL,
            item_count    INTEGER,
            path          TEXT,
            summary       TEXT
        )
    """)
    conn.commit()
    return conn


def unseen(items: list[Item]) -> list[Item]:
    """Drop dedup items whose (source, id) exist. Non-dedup items pass through."""
    if not items:
        return []
    
    conn = _get_conn()
    try:
        # Separate dedup vs non-dedup items
        dedup_items = [it for it in items if getattr(it, '_dedup', True)]
        non_dedup_items = [it for it in items if not getattr(it, '_dedup', True)]
        
        if not dedup_items:
            return non_dedup_items
        
        # Check which dedup items exist
        placeholders = ','.join(['(?,?)'] * len(dedup_items))
        query = f"""
            SELECT source, item_id FROM seen_items 
            WHERE (source, item_id) IN ({placeholders})
        """
        params = []
        for item in dedup_items:
            params.extend([item.source, item.id])
        
        cursor = conn.execute(query, params)
        seen_set = set(cursor.fetchall())
        
        # Keep only unseen dedup items
        fresh_dedup = [
            item for item in dedup_items 
            if (item.source, item.id) not in seen_set
        ]
        
        return fresh_dedup + non_dedup_items
    finally:
        conn.close()


def record(items: list[Item], briefing_date: str) -> None:
    """Insert dedup'd items with first_seen_at = now. Non-dedup never recorded."""
    if not items:
        return
    
    conn = _get_conn()
    try:
        now = datetime.utcnow().isoformat()
        dedup_items = [it for it in items if getattr(it, '_dedup', True)]
        
        rows = [
            (item.source, item.id, item.title, item.url, now, briefing_date)
            for item in dedup_items
        ]
        
        if rows:
            conn.executemany(
                """
                INSERT OR IGNORE INTO seen_items 
                (source, item_id, title, url, first_seen_at, briefing_date)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                rows
            )
            conn.commit()
    finally:
        conn.close()


def record_briefing(
    briefing_date: str,
    generated_at: str,
    item_count: int,
    path: str | None,
    summary: str
) -> None:
    """Record briefing metadata."""
    conn = _get_conn()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO briefings 
            (briefing_date, generated_at, item_count, path, summary)
            VALUES (?, ?, ?, ?, ?)
            """,
            (briefing_date, generated_at, item_count, path, summary)
        )
        conn.commit()
    finally:
        conn.close()


def expire(days: int = 30) -> int:
    """Delete items older than days. Returns count deleted."""
    conn = _get_conn()
    try:
        cursor = conn.execute(
            """
            DELETE FROM seen_items 
            WHERE first_seen_at < datetime('now', ? || ' days')
            """,
            (f'-{days}',)
        )
        deleted = cursor.rowcount
        conn.commit()
        return deleted
    finally:
        conn.close()
