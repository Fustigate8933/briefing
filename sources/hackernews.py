"""Hacker News source: HN Firebase API (no key)."""
import asyncio
import logging

import httpx

from sources import Item, register_source


logger = logging.getLogger(__name__)


class HackerNewsSource:
    """Hacker News top stories source."""
    name = "hackernews"
    dedup = True
    
    async def fetch(self, cfg: dict) -> list[Item]:
        """Fetch top HN stories. Returns [] on failure."""
        try:
            sources_cfg = cfg.get("sources", {})
            limit = sources_cfg.get("hackernews_limit", 10)
            
            async with httpx.AsyncClient(timeout=15.0) as client:
                # Get top story IDs
                resp = await client.get(
                    "https://hacker-news.firebaseio.com/v0/topstories.json"
                )
                resp.raise_for_status()
                story_ids = resp.json()[:limit]
                
                # Fetch each story in parallel
                tasks = [_fetch_story(client, story_id) for story_id in story_ids]
                stories = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Filter out failures
            items = []
            for story in stories:
                if isinstance(story, Item):
                    items.append(story)
                elif isinstance(story, Exception):
                    logger.warning(f"HN story fetch failed: {story}")
            
            return items
            
        except Exception as e:
            logger.error(f"HN fetch failed: {e}")
            return []


async def _fetch_story(client: httpx.AsyncClient, story_id: int) -> Item:
    """Fetch a single story."""
    resp = await client.get(
        f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json"
    )
    resp.raise_for_status()
    data = resp.json()
    
    # Extract fields
    title = data.get("title", "")
    url = data.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
    text = data.get("text", "")
    score = data.get("score", 0)
    
    # Build summary
    summary = f"{score} points"
    if text:
        # Strip HTML tags (basic)
        clean_text = text.replace("<p>", " ").replace("</p>", " ")
        clean_text = " ".join(clean_text.split())
        if len(clean_text) > 150:
            clean_text = clean_text[:147] + "..."
        summary = f"{score} points. {clean_text}"
    
    timestamp = None
    if "time" in data:
        from datetime import datetime
        timestamp = datetime.utcfromtimestamp(data["time"]).isoformat()
    
    return Item(
        id=str(story_id),
        source="hackernews",
        title=title,
        summary=summary,
        url=url,
        timestamp=timestamp,
        _dedup=True
    )


# Register the source
hackernews = HackerNewsSource()
register_source(hackernews)
