#!/usr/bin/env python3
"""Extract spoken script sample from a quick test run."""
import sys
from pathlib import Path
from datetime import datetime

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Mock minimal items for testing
from sources import Item
import spoken

try:
    import tomllib
except ImportError:
    import tomli as tomllib

# Load config
config_path = project_root / "config.toml"
with open(config_path, "rb") as f:
    cfg = tomllib.load(f)

# Create some test items
test_items = [
    Item(
        id="test_weather",
        source="weather",
        title="Today's Weather",
        summary="Partly cloudy with a high of 68°F (20°C) and a low of 52°F (11°C). No precipitation expected.",
        url=None,
        timestamp=None
    ),
    Item(
        id="test_hn_1",
        source="hackernews",
        title="New AI Model Achieves 95% Accuracy",
        summary="Researchers at MIT have developed a new transformer-based model that achieves 95% accuracy on benchmark tasks.",
        url="https://news.ycombinator.com/item?id=123456",
        timestamp="2026-12-08T10:00:00Z"
    ),
    Item(
        id="test_arxiv_1",
        source="arxiv",
        title="Efficient Fine-Tuning of Large Language Models",
        summary="We present a novel method for parameter-efficient fine-tuning of LLMs using 10K+ examples.",
        url="https://arxiv.org/abs/2612.12345",
        timestamp="2026-12-08T08:30:00Z"
    )
]

today_str = datetime.now().strftime("%B %d, %Y")

print("=== Spoken Script Generation Sample ===")
print()
print(f"Date: {today_str}")
print(f"Test items: {len(test_items)}")
print()
print("Generating spoken script...")
print()

script = spoken.generate_spoken_script(test_items, cfg, today_str)

print("=" * 60)
print("SPOKEN SCRIPT OUTPUT:")
print("=" * 60)
print()
print(script)
print()
print("=" * 60)
print()

# Verify it's clean (no markdown, no URLs)
issues = []
if "[" in script and "](" in script:
    issues.append("Contains markdown links")
if "http://" in script or "https://" in script:
    issues.append("Contains URLs")
if script.count("#") > 0 and "##" in script:
    issues.append("Contains markdown headers")
if "10K+" in script:
    issues.append("Contains unexpanded abbreviation '10K+'")

if issues:
    print("⚠ Issues found:")
    for issue in issues:
        print(f"  - {issue}")
else:
    print("✓ Script is clean (no markdown, URLs, or unexpanded abbreviations)")

print()
print(f"Script length: {len(script)} characters")
print(f"Estimated speech time (150 wpm): ~{len(script.split()) / 150:.1f} minutes")
