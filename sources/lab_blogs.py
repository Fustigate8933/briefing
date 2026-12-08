"""AI lab blog RSS/Atom source."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

import feedparser
import httpx

from sources import Item, register_source


logger = logging.getLogger(__name__)


class LabBlogsSource:
    """AI lab blog RSS/Atom feed aggregator."""
    name = "lab_blogs"
    dedup = True
    
    async def fetch(self, cfg: dict) -> list[Item]:
        """Fetch recent posts from AI lab blogs. Returns [] on failure."""
        try:
            sources_cfg = cfg.get("sources", {})
            feed_urls = sources_cfg.get("lab_blogs_feeds", [])
            per_feed_limit = sources_cfg.get("lab_blogs_per_feed_limit", 5)
            
            if not feed_urls:
                logger.warning("No lab_blogs_feeds configured")
                return []
            
            # Fetch all feeds in parallel
            tasks = [
                _fetch_feed(url, per_feed_limit) 
                for url in feed_urls
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Flatten results (skip exceptions)
            all_items = []
            for result in results:
                if isinstance(result, list):
                    all_items.extend(result)
                elif isinstance(result, Exception):
                    logger.warning(f"Feed fetch failed: {result}")
            
            return all_items
            
        except Exception as e:
            logger.error(f"Lab blogs fetch failed: {e}")
            return []


async def _fetch_feed(url: str, limit: int) -> list[Item]:
    """Fetch and parse a single RSS/Atom feed."""
    # Fetch feed content (follow redirects)
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        feed_content = resp.text
    
    # Parse with feedparser
    feed = feedparser.parse(feed_content)
    
    if not feed.entries:
        logger.warning(f"No entries in feed: {url}")
        return []
    
    # Filter to recent entries (last ~7 days)
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    items = []
    
    for entry in feed.entries[:limit]:
        # Extract timestamp
        timestamp = None
        published = None
        
        if hasattr(entry, 'published_parsed') and entry.published_parsed:
            published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
        elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
            published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
        
        # Skip old entries
        if published and published < cutoff:
            continue
        
        if published:
            timestamp = published.isoformat()
        
        # Extract fields
        entry_id = entry.get('id') or entry.get('link', '')
        title = entry.get('title', 'Untitled')
        summary = entry.get('summary', '') or entry.get('description', '')
        link = entry.get('link', '')
        
        # Clean up summary (remove HTML tags, trim)
        summary = _clean_html(summary)
        if len(summary) > 300:
            summary = summary[:297] + "..."
        
        items.append(Item(
            id=entry_id,
            source="lab_blogs",
            title=title,
            summary=summary,
            url=link or None,
            timestamp=timestamp,
            _dedup=True
        ))
    
    return items


def _clean_html(text: str) -> str:
    """Basic HTML tag removal."""
    # Simple stripping of common tags
    import re
    text = re.sub(r'<[^>]+>', '', text)
    text = ' '.join(text.split())
    return text


# Register the source
lab_blogs = LabBlogsSource()
register_source(lab_blogs)
