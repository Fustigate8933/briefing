"""Source interface and Item data shape."""
from dataclasses import dataclass
from typing import Protocol


@dataclass
class Item:
    """Uniform data shape from all sources."""
    id: str            # stable per-source id: HN item id, Guardian id, etc.
    source: str        # "hackernews" | "weather" | "guardian" | ...
    title: str
    summary: str       # abstract / body snippet / formatted value
    url: str | None
    timestamp: str | None   # ISO 8601 if the source gives one
    _dedup: bool = True     # False for weather; internal flag


class Source(Protocol):
    """Source interface. Each source is an async fetch() function."""
    name: str
    dedup: bool
    
    async def fetch(self, cfg: dict) -> list[Item]:
        """Fetch items. Must not raise on normal failure (log and return [])."""
        ...


# Source registry (populated by imports)
SOURCES: dict[str, Source] = {}


def register_source(source: Source) -> Source:
    """Register a source by name."""
    SOURCES[source.name] = source
    return source
