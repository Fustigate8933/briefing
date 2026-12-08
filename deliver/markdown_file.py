"""Markdown file deliverer: write dated briefing file."""
import logging
from pathlib import Path

from deliver import register_deliverer


logger = logging.getLogger(__name__)


class MarkdownFileDeliverer:
    """Write briefing to markdown file."""
    name = "markdown_file"
    
    def deliver(self, briefing_md: str, date: str, cfg: dict) -> str | None:
        """Write to briefings/<date>.md. Returns path."""
        try:
            briefings_dir = Path(__file__).parent.parent / "briefings"
            briefings_dir.mkdir(parents=True, exist_ok=True)
            
            filepath = briefings_dir / f"{date}.md"
            filepath.write_text(briefing_md, encoding="utf-8")
            
            logger.info(f"Wrote briefing to {filepath}")
            return str(filepath)
            
        except Exception as e:
            logger.error(f"Markdown file delivery failed: {e}")
            return None


# Register the deliverer
markdown_file = MarkdownFileDeliverer()
register_deliverer(markdown_file)
