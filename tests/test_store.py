"""Tests for store.py dedup and expiry logic."""
import os
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

# Point store to temp db for tests
import store
from sources import Item


def test_dedup():
    """Prove same HN id not returned twice across two runs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Override DB path for test
        original_db_path = store.DB_PATH
        store.DB_PATH = Path(tmpdir) / "test.db"
        
        try:
            # First run: 3 items
            items1 = [
                Item("123", "hackernews", "Title 1", "Summary 1", "http://test.com/1", None, True),
                Item("456", "hackernews", "Title 2", "Summary 2", "http://test.com/2", None, True),
                Item("789", "hackernews", "Title 3", "Summary 3", "http://test.com/3", None, True),
            ]
            
            fresh1 = store.unseen(items1)
            assert len(fresh1) == 3, f"Expected 3 fresh items, got {len(fresh1)}"
            
            store.record(fresh1, "2026-12-08")
            
            # Second run: 2 overlapping + 1 new
            items2 = [
                Item("123", "hackernews", "Title 1", "Summary 1", "http://test.com/1", None, True),  # duplicate
                Item("456", "hackernews", "Title 2", "Summary 2", "http://test.com/2", None, True),  # duplicate
                Item("999", "hackernews", "Title 4", "Summary 4", "http://test.com/4", None, True),  # new
            ]
            
            fresh2 = store.unseen(items2)
            assert len(fresh2) == 1, f"Expected 1 fresh item, got {len(fresh2)}"
            assert fresh2[0].id == "999", f"Expected id=999, got {fresh2[0].id}"
            
            print("✓ Dedup test passed: same HN id not returned twice")
            
        finally:
            store.DB_PATH = original_db_path


def test_expiry():
    """Prove expire() drops 31-day-old row, keeps 29-day-old one."""
    with tempfile.TemporaryDirectory() as tmpdir:
        original_db_path = store.DB_PATH
        store.DB_PATH = Path(tmpdir) / "test.db"
        
        try:
            conn = store._get_conn()
            
            # Insert two items with different ages
            now = datetime.utcnow()
            old_date = (now - timedelta(days=31)).isoformat()
            recent_date = (now - timedelta(days=29)).isoformat()
            
            conn.execute(
                "INSERT INTO seen_items (source, item_id, title, url, first_seen_at, briefing_date) VALUES (?, ?, ?, ?, ?, ?)",
                ("test", "old", "Old Item", "http://old.com", old_date, "2026-11-07")
            )
            conn.execute(
                "INSERT INTO seen_items (source, item_id, title, url, first_seen_at, briefing_date) VALUES (?, ?, ?, ?, ?, ?)",
                ("test", "recent", "Recent Item", "http://recent.com", recent_date, "2026-12-09")
            )
            conn.commit()
            conn.close()
            
            # Check before expiry
            conn = store._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM seen_items")
            count_before = cursor.fetchone()[0]
            conn.close()
            assert count_before == 2, f"Expected 2 items before expiry, got {count_before}"
            
            # Run expiry
            deleted = store.expire(30)
            
            # Check after expiry
            conn = store._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM seen_items")
            count_after = cursor.fetchone()[0]
            
            cursor = conn.execute("SELECT item_id FROM seen_items")
            remaining = cursor.fetchall()
            conn.close()
            
            assert deleted == 1, f"Expected 1 deleted, got {deleted}"
            assert count_after == 1, f"Expected 1 item after expiry, got {count_after}"
            assert remaining[0][0] == "recent", f"Expected 'recent' to remain, got {remaining[0][0]}"
            
            print("✓ Expiry test passed: 31-day-old dropped, 29-day-old kept")
            
        finally:
            store.DB_PATH = original_db_path


def test_weather_passthrough():
    """Prove weather (dedup=False) always passes through and is never recorded."""
    with tempfile.TemporaryDirectory() as tmpdir:
        original_db_path = store.DB_PATH
        store.DB_PATH = Path(tmpdir) / "test.db"
        
        try:
            # Weather item
            weather = Item("today", "weather", "Weather", "Sunny", None, None, False)
            weather._dedup = False
            
            # First run
            fresh1 = store.unseen([weather])
            assert len(fresh1) == 1, f"Expected weather to pass through"
            
            store.record(fresh1, "2026-12-08")
            
            # Check it wasn't recorded
            conn = store._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM seen_items WHERE source='weather'")
            count = cursor.fetchone()[0]
            conn.close()
            
            assert count == 0, f"Weather should not be recorded, found {count} rows"
            
            # Second run - weather should still pass through
            fresh2 = store.unseen([weather])
            assert len(fresh2) == 1, f"Expected weather to pass through again"
            
            print("✓ Weather passthrough test passed: never recorded, always fresh")
            
        finally:
            store.DB_PATH = original_db_path


if __name__ == "__main__":
    test_dedup()
    test_expiry()
    test_weather_passthrough()
    print("\n✓ All store tests passed")
