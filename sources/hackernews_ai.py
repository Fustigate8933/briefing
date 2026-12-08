"""Hacker News AI-focused source: Algolia HN Search API."""
import logging
from datetime import datetime

import httpx

from sources import Item, register_source


logger = logging.getLogger(__name__)


class HackerNewsAISource:
    """Hacker News AI-related stories via Algolia Search API."""
    name = "hackernews_ai"
    dedup = True
    
    async def fetch(self, cfg: dict) -> list[Item]:
        """Fetch AI-related HN stories. Returns [] on failure."""
        try:
            sources_cfg = cfg.get("sources", {})
            limit = sources_cfg.get("hackernews_ai_limit", 10)
            
            # Query terms for AI/ML content
            query = 'AI OR LLM OR GPT OR "language model" OR Anthropic OR OpenAI OR "machine learning"'
            
            url = "https://hn.algolia.com/api/v1/search_by_date"
            params = {
                "query": query,
                "tags": "story",
                "hitsPerPage": limit
            }
            
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
            
            items = []
            for hit in data.get("hits", []):
                story_id = hit.get("objectID")
                title = hit.get("title", "")
                url_link = hit.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
                points = hit.get("points", 0)
                
                # Build summary
                summary = f"{points} points"
                
                # Try to include comment snippet if available
                comment_text = hit.get("story_text", "") or hit.get("comment_text", "")
                if comment_text:
                    clean_text = " ".join(comment_text.split())
                    if len(clean_text) > 150:
                        clean_text = clean_text[:147] + "..."
                    summary = f"{points} points. {clean_text}"
                
                # Timestamp
                timestamp = None
                created_at = hit.get("created_at")
                if created_at:
                    # ISO format from Algolia
                    timestamp = created_at
                
                items.append(Item(
                    id=story_id,
                    source="hackernews_ai",
                    title=title,
                    summary=summary,
                    url=url_link,
                    timestamp=timestamp,
                    _dedup=True
                ))
            
            return items
            
        except Exception as e:
            logger.error(f"HN AI fetch failed: {e}")
            return []


# Register the source
hackernews_ai = HackerNewsAISource()
register_source(hackernews_ai)
