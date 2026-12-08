"""arXiv API source for recent AI/ML papers."""
import logging
from datetime import datetime, timedelta, timezone
import xml.etree.ElementTree as ET

import httpx

from sources import Item, register_source


logger = logging.getLogger(__name__)


class ArxivSource:
    """arXiv API source for recent submissions."""
    name = "arxiv"
    dedup = True
    
    async def fetch(self, cfg: dict) -> list[Item]:
        """Fetch recent arXiv papers. Returns [] on failure."""
        try:
            sources_cfg = cfg.get("sources", {})
            categories = sources_cfg.get("arxiv_categories", ["cs.LG", "cs.AI", "cs.CL"])
            limit = sources_cfg.get("arxiv_limit", 5)
            
            # Build query: (cat:cs.LG OR cat:cs.AI OR cat:cs.CL)
            cat_query = " OR ".join(f"cat:{cat}" for cat in categories)
            
            # Query recent submissions (last ~2 days)
            # sortBy=submittedDate, sortOrder=descending
            url = "http://export.arxiv.org/api/query"
            params = {
                "search_query": cat_query,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
                "max_results": limit
            }
            
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                xml_content = resp.text
            
            # Parse Atom XML
            root = ET.fromstring(xml_content)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            
            items = []
            cutoff = datetime.now(timezone.utc) - timedelta(days=2)
            
            for entry in root.findall("atom:entry", ns):
                # Extract fields
                arxiv_id = entry.find("atom:id", ns).text.split("/abs/")[-1]
                title = entry.find("atom:title", ns).text.strip()
                summary = entry.find("atom:summary", ns).text.strip()
                link = entry.find("atom:id", ns).text
                
                # Published date
                published_str = entry.find("atom:published", ns).text
                published = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
                
                # Skip old entries
                if published < cutoff:
                    continue
                
                # Trim summary
                summary = " ".join(summary.split())
                if len(summary) > 400:
                    summary = summary[:397] + "..."
                
                items.append(Item(
                    id=arxiv_id,
                    source="arxiv",
                    title=title,
                    summary=summary,
                    url=link,
                    timestamp=published.isoformat(),
                    _dedup=True
                ))
            
            return items
            
        except Exception as e:
            logger.error(f"arXiv fetch failed: {e}")
            return []


# Register the source
arxiv = ArxivSource()
register_source(arxiv)
