"""Briefing entrypoint: gather → summarize → deliver → record."""
import asyncio
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import tomllib
except ImportError:
    import tomli as tomllib

from dotenv import load_dotenv

import store
from sources import SOURCES
from deliver import DELIVERERS
import summarize
import spoken


# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


async def run_briefing(cfg: dict) -> None:
    """Main briefing pipeline."""
    # 1. Load enabled sources
    enabled_source_names = cfg.get("sources", {}).get("enabled", [])
    enabled_sources = []
    
    for name in enabled_source_names:
        source = SOURCES.get(name)
        if source:
            enabled_sources.append(source)
        else:
            logger.warning(f"Unknown source '{name}' in config")
    
    if not enabled_sources:
        logger.error("No enabled sources")
        return
    
    logger.info(f"Gathering from {len(enabled_sources)} sources: {[s.name for s in enabled_sources]}")
    
    # 2. Gather items in parallel
    tasks = [source.fetch(cfg) for source in enabled_sources]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Flatten results (skip exceptions)
    all_items = []
    for result in results:
        if isinstance(result, list):
            all_items.extend(result)
        elif isinstance(result, Exception):
            logger.error(f"Source failed: {result}")
    
    logger.info(f"Gathered {len(all_items)} total items")
    
    # 3. Filter to unseen items
    fresh_items = store.unseen(all_items)
    logger.info(f"After dedup: {len(fresh_items)} fresh items")
    
    if not fresh_items:
        logger.info("No new items to deliver")
        return
    
    # 4. Summarize (v1: goals_suggestions=None)
    logger.info("Generating summary...")
    today_dt = datetime.now()
    today_formatted = today_dt.strftime("%B %d, %Y")
    summary_text = summarize.summarize(fresh_items, None, cfg, today_formatted)
    
    # 4b. Generate spoken-friendly script for TTS
    # Only generate if TTS is enabled to avoid unnecessary work
    spoken_script = None
    today_date = datetime.now().strftime("%Y-%m-%d")  # Define early for script saving
    if "tts" in cfg.get("deliver", {}).get("enabled", []):
        logger.info("Generating spoken script for TTS...")
        spoken_script = spoken.generate_spoken_script(fresh_items, cfg, today_formatted)
        # Log first 200 chars of spoken script for verification
        if spoken_script:
            preview = spoken_script[:200].replace('\n', ' ')
            logger.info(f"Spoken script preview: {preview}...")
            # Save full script for inspection
            from pathlib import Path
            briefings_dir = Path("briefings")
            briefings_dir.mkdir(parents=True, exist_ok=True)
            script_path = briefings_dir / f"{today_date}.spoken.txt"
            script_path.write_text(spoken_script)
            logger.info(f"Full spoken script saved to {script_path}")
    
    # 5. Deliver to enabled channels
    today = today_date
    enabled_deliverer_names = cfg.get("deliver", {}).get("enabled", [])
    
    # Pass spoken script to deliverers via config (clean way to extend deliverer data)
    # TTS deliverer will use this; others ignore it
    if spoken_script:
        cfg["_spoken_script"] = spoken_script
    
    md_path = None
    for name in enabled_deliverer_names:
        deliverer = DELIVERERS.get(name)
        if deliverer:
            logger.info(f"Delivering via {name}")
            result = deliverer.deliver(summary_text, today, cfg)
            if name == "markdown_file" and result:
                md_path = result
        else:
            logger.warning(f"Unknown deliverer '{name}' in config")
    
    # 6. Record items and briefing metadata
    logger.info("Recording to database...")
    store.record(fresh_items, today)
    store.record_briefing(
        briefing_date=today,
        generated_at=datetime.now(timezone.utc).isoformat(),
        item_count=len(fresh_items),
        path=md_path,
        summary=summary_text
    )
    
    # 7. Expire old items (must come after unseen() within a run)
    deleted = store.expire(30)
    logger.info(f"Expired {deleted} old items")
    
    logger.info("Briefing complete")


def main():
    """Entry point."""
    # Load environment variables from .env
    load_dotenv()
    
    # Load config
    config_path = Path(__file__).parent / "config.toml"
    if not config_path.exists():
        logger.error(f"Config not found: {config_path}")
        sys.exit(1)
    
    with open(config_path, "rb") as f:
        cfg = tomllib.load(f)
    
    # Import source and deliverer modules to populate registries
    import sources.weather
    import sources.hackernews
    import sources.lab_blogs
    import sources.arxiv
    import sources.hackernews_ai
    import sources.guardian
    import deliver.terminal
    import deliver.markdown_file
    import deliver.line
    import deliver.tts
    import deliver.line_audio
    
    # Run the pipeline
    asyncio.run(run_briefing(cfg))


if __name__ == "__main__":
    main()
