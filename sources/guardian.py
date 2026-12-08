"""Guardian Open Platform content API source."""
import asyncio
import logging
import os
from datetime import datetime

import httpx

from sources import Item, register_source


logger = logging.getLogger(__name__)


class GuardianSource:
    """Fetch recent articles from The Guardian."""
    name = "guardian"
    dedup = True
    
    async def fetch(self, cfg: dict) -> list[Item]:
        """Fetch recent Guardian articles."""
        api_key = os.environ.get("GUARDIAN_API_KEY", "").strip()
        
        if not api_key:
            logger.warning("guardian: GUARDIAN_API_KEY not set, skipping")
            return []
        
        # Get config (with defaults)
        section = cfg.get("guardian_section", "world")
        page_size = cfg.get("guardian_limit", 5)
        
        try:
            async with httpx.AsyncClient() as client:
                params = {
                    "api-key": api_key,
                    "section": section,
                    "order-by": "newest",
                    "show-fields": "trailText,standfirst",
                    "page-size": page_size
                }
                
                response = await client.get(
                    "https://content.guardianapis.com/search",
                    params=params,
                    timeout=10.0
                )
                response.raise_for_status()
                data = response.json()
                
                articles = data.get("response", {}).get("results", [])
                items = []
                
                for article in articles:
                    # Use trailText or standfirst as summary
                    fields = article.get("fields", {})
                    summary = (
                        fields.get("trailText") or 
                        fields.get("standfirst") or 
                        ""
                    ).strip()
                    
                    items.append(Item(
                        id=article["id"],
                        source="guardian",
                        title=article.get("webTitle", ""),
                        summary=summary,
                        url=article.get("webUrl"),
                        timestamp=article.get("webPublicationDate")
                    ))
                
                logger.info(f"guardian: fetched {len(items)} articles")
                return items
                
        except httpx.HTTPError as e:
            logger.error(f"guardian: HTTP error: {e}")
            return []
        except Exception as e:
            logger.error(f"guardian: unexpected error: {e}")
            return []


# Register the source
register_source(GuardianSource())
