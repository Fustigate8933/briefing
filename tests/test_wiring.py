"""Pipeline wiring test: verify flow without real network/model."""
import asyncio
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import store
from sources import Item, Source, register_source, SOURCES
from deliver import Deliverer, register_deliverer, DELIVERERS
import summarize


class MockWeatherSource:
    """Mock weather source."""
    name = "mock_weather"
    dedup = False
    
    async def fetch(self, cfg):
        return [Item("today", "weather", "Mock Weather", "Sunny, 72°F", None, None, False)]


class MockNewsSource:
    """Mock news source."""
    name = "mock_news"
    dedup = True
    
    async def fetch(self, cfg):
        return [
            Item("1", "mock_news", "News 1", "Summary 1", "http://test.com/1", None, True),
            Item("2", "mock_news", "News 2", "Summary 2", "http://test.com/2", None, True),
        ]


class MockDeliverer:
    """Mock deliverer."""
    name = "mock_deliver"
    
    def __init__(self):
        self.delivered = []
    
    def deliver(self, briefing_md, date, cfg):
        self.delivered.append((briefing_md, date))
        return f"/mock/path/{date}.md"


async def test_pipeline_wiring():
    """Test the full pipeline with mocked sources/deliverer."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Set up temp db
        original_db_path = store.DB_PATH
        store.DB_PATH = Path(tmpdir) / "test.db"
        
        try:
            # Register mock sources and deliverer
            mock_weather = MockWeatherSource()
            mock_news = MockNewsSource()
            mock_deliverer = MockDeliverer()
            
            SOURCES[mock_weather.name] = mock_weather
            SOURCES[mock_news.name] = mock_news
            DELIVERERS[mock_deliverer.name] = mock_deliverer
            
            # Mock config
            cfg = {
                "sources": {"enabled": ["mock_weather", "mock_news"]},
                "deliver": {"enabled": ["mock_deliver"]},
                "model": {"backend": "fallback"}
            }
            
            # Gather sources
            tasks = [mock_weather.fetch(cfg), mock_news.fetch(cfg)]
            results = await asyncio.gather(*tasks)
            
            all_items = []
            for result in results:
                all_items.extend(result)
            
            assert len(all_items) == 3, f"Expected 3 items, got {len(all_items)}"
            
            # Filter unseen
            fresh = store.unseen(all_items)
            assert len(fresh) == 3, f"Expected 3 fresh items first run, got {len(fresh)}"
            
            # Summarize (will use fallback)
            summary = summarize.summarize(fresh, None, cfg)
            assert "Mock Weather" in summary, "Weather should be in summary"
            assert "News 1" in summary, "News 1 should be in summary"
            
            # Deliver
            mock_deliverer.deliver(summary, "2026-12-08", cfg)
            assert len(mock_deliverer.delivered) == 1, "Should have one delivery"
            
            # Record
            store.record(fresh, "2026-12-08")
            store.record_briefing("2026-12-08", "2026-12-08T12:00:00", len(fresh), "/mock/path/2026-12-08.md", summary)
            
            # Expire
            deleted = store.expire(30)
            assert deleted == 0, f"Should not delete fresh items, deleted {deleted}"
            
            # Second run - news should dedup, weather should not
            tasks2 = [mock_weather.fetch(cfg), mock_news.fetch(cfg)]
            results2 = await asyncio.gather(*tasks2)
            all_items2 = []
            for result in results2:
                all_items2.extend(result)
            
            fresh2 = store.unseen(all_items2)
            # Weather (dedup=False) + 0 new news items = 1 item
            assert len(fresh2) == 1, f"Expected 1 fresh item (weather only), got {len(fresh2)}"
            assert fresh2[0].source == "weather", f"Expected weather, got {fresh2[0].source}"
            
            print("✓ Pipeline wiring test passed: gather → unseen → summarize → deliver → record → expire")
            
        finally:
            store.DB_PATH = original_db_path
            # Clean up registries
            SOURCES.pop("mock_weather", None)
            SOURCES.pop("mock_news", None)
            DELIVERERS.pop("mock_deliver", None)


if __name__ == "__main__":
    asyncio.run(test_pipeline_wiring())
    print("\n✓ Pipeline wiring verified (without real network/model)")
