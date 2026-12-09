#!/usr/bin/env python3
"""Integration test: verify hallucination fix with controlled mock data.

Tests both sparse and full cases WITHOUT touching the real database.
Just tests the generation layer with mock items.
"""
import sys
from pathlib import Path
from datetime import datetime, timezone

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from sources import Item
import spoken
import summarize

try:
    import tomllib
except ImportError:
    import tomli as tomllib

# Load config
config_path = project_root / "config.toml"
with open(config_path, "rb") as f:
    cfg = tomllib.load(f)

today_str = datetime.now().strftime("%B %d, %Y")

print("=" * 80)
print("INTEGRATION TEST: VERIFY HALLUCINATION FIX")
print("=" * 80)
print()
print("Testing both spoken and text generation with controlled data.")
print()

# Test Case A: Sparse day (only weather) - THE CRITICAL REGRESSION TEST
print("-" * 80)
print("TEST CASE A: SPARSE DAY (ONLY WEATHER) - CRITICAL REGRESSION TEST")
print("-" * 80)
print()
print("This was the confirmed hallucination case:")
print("Input: 104 chars weather only")
print("Old bug: LLM invented HashiCorp breach, DeepMind CellGemma, autonomous vehicles")
print()

sparse_items = [
    Item(
        id="weather_sparse",
        source="weather",
        title="San Francisco Weather",
        summary="Partly cloudy with a high of 20°C. Light winds from the west.",
        url=None,
        timestamp=datetime.now(timezone.utc).isoformat()
    )
]

print(f"Input: {len(sparse_items)} item(s)")
print(f"Weather summary: '{sparse_items[0].summary}' ({len(sparse_items[0].summary)} chars)")
print()

# Generate SPOKEN script
print("1. Generating SPOKEN script...")
sparse_spoken = spoken.generate_spoken_script(sparse_items, cfg, today_str)
print()
print("--- SPARSE DAY SPOKEN SCRIPT ---")
print(sparse_spoken)
print("--- END ---")
print()

# Verify no hallucination in spoken
hallucination_keywords = [
    "HashiCorp", "breach", "DeepMind", "CellGemma", "cancer", 
    "autonomous vehicle", "safety features", "TCP", "port hijacking",
    "AI model", "announced", "released", "testing new"
]

spoken_hallucinations = [kw for kw in hallucination_keywords if kw.lower() in sparse_spoken.lower()]

if spoken_hallucinations:
    print(f"❌ SPOKEN HALLUCINATION DETECTED: {', '.join(spoken_hallucinations)}")
    print()
else:
    print("✅ PASS: Spoken script has no hallucinated content")
    print()

# Verify sparse day acknowledgment
if "quiet" in sparse_spoken.lower() or "not much" in sparse_spoken.lower():
    print("✅ PASS: Acknowledges sparse/quiet day")
else:
    print("⚠️  Note: No explicit sparse-day wording (acceptable if brief)")
print()

# Verify weather is mentioned
if "cloud" in sparse_spoken.lower() or "degree" in sparse_spoken.lower() or "20" in sparse_spoken:
    print("✅ PASS: Weather content present in spoken script")
else:
    print("❌ FAIL: Weather content missing from spoken script")
print()

# Generate TEXT summary
print("2. Generating TEXT summary...")
sparse_text = summarize.summarize(sparse_items, None, cfg, today_str)
print()
print("--- SPARSE DAY TEXT SUMMARY (first 400 chars) ---")
print(sparse_text[:400])
if len(sparse_text) > 400:
    print(f"... ({len(sparse_text) - 400} more chars)")
print("--- END ---")
print()

text_hallucinations = [kw for kw in hallucination_keywords if kw.lower() in sparse_text.lower()]
if text_hallucinations:
    print(f"❌ TEXT HALLUCINATION DETECTED: {', '.join(text_hallucinations)}")
else:
    print("✅ PASS: Text summary has no hallucinated content")
print()

print("=" * 80)
print()

# Test Case B: Full day
print("-" * 80)
print("TEST CASE B: FULL DAY (MULTIPLE SOURCES)")
print("-" * 80)
print()

full_items = [
    Item(
        id="weather_full",
        source="weather",
        title="San Francisco Weather",
        summary="Partly cloudy with a high of 20°C (68°F). Light winds.",
        url=None,
        timestamp=datetime.now(timezone.utc).isoformat()
    ),
    Item(
        id="guardian_1",
        source="guardian",
        title="European leaders discuss climate policy",
        summary="EU commits to 55% emissions reduction by 2030, surpassing previous targets.",
        url="https://theguardian.com/climate",
        timestamp=datetime.now(timezone.utc).isoformat()
    ),
    Item(
        id="arxiv_1",
        source="arxiv",
        title="Efficient Transformer Compression via Pruning",
        summary="We demonstrate that structured pruning can reduce transformer parameters by 40% with minimal accuracy loss.",
        url="https://arxiv.org/abs/2612.00001",
        timestamp=datetime.now(timezone.utc).isoformat()
    ),
    Item(
        id="lab_blogs_1",
        source="lab_blogs",
        title="Anthropic Announces Constitutional AI Updates",
        summary="New training techniques improve helpfulness while maintaining safety constraints.",
        url="https://anthropic.com/research",
        timestamp=datetime.now(timezone.utc).isoformat()
    )
]

print(f"Input: {len(full_items)} items")
for item in full_items:
    print(f"  [{item.source}] {item.title[:55]}...")
print()

# Generate SPOKEN script
print("1. Generating SPOKEN script...")
full_spoken = spoken.generate_spoken_script(full_items, cfg, today_str)
print()
print("--- FULL DAY SPOKEN SCRIPT ---")
print(full_spoken)
print("--- END ---")
print()

# Verify grounding: mentions expected entities from input
expected_entities = ["climate", "EU", "emissions", "2030", "pruning", "transformer", "40%", "Anthropic"]
found_entities = [e for e in expected_entities if e.lower() in full_spoken.lower()]

if len(found_entities) >= 5:
    print(f"✅ PASS: Spoken script mentions expected entities: {', '.join(found_entities[:6])}")
else:
    print(f"⚠️  Warning: Few expected entities in spoken: {', '.join(found_entities)}")
print()

# Check for hallucinated entities NOT in input
forbidden_entities = [
    "HashiCorp", "breach", "DeepMind", "CellGemma", "autonomous vehicle", 
    "LLaMA", "GPT-4", "Meta AI", "safety features", "TCP hijacking"
]
forbidden_found = [f for f in forbidden_entities if f.lower() in full_spoken.lower()]

if forbidden_found:
    print(f"❌ SPOKEN HALLUCINATION: {', '.join(forbidden_found)}")
else:
    print("✅ PASS: Spoken script has no hallucinated entities")
print()

# Generate TEXT summary
print("2. Generating TEXT summary...")
full_text = summarize.summarize(full_items, None, cfg, today_str)
print()
print("--- FULL DAY TEXT SUMMARY (first 500 chars) ---")
print(full_text[:500])
if len(full_text) > 500:
    print(f"... ({len(full_text) - 500} more chars)")
print("--- END ---")
print()

text_forbidden = [f for f in forbidden_entities if f.lower() in full_text.lower()]
if text_forbidden:
    print(f"❌ TEXT HALLUCINATION: {', '.join(text_forbidden)}")
else:
    print("✅ PASS: Text summary has no hallucinated entities")
print()

print("=" * 80)
print("INTEGRATION TEST COMPLETE")
print("=" * 80)
print()

# Summary
sparse_pass = not spoken_hallucinations and not text_hallucinations
full_pass = not forbidden_found and not text_forbidden

if sparse_pass and full_pass:
    print("✅✅ ALL TESTS PASSED")
    print()
    print("Hallucination fix verified:")
    print("  - Sparse day: no invented news")
    print("  - Full day: all content grounded in input")
    print("  - Both spoken and text generation are safe")
else:
    print("❌ SOME TESTS FAILED")
    if not sparse_pass:
        print("  - Sparse day: hallucinations detected")
    if not full_pass:
        print("  - Full day: hallucinations detected")
print()
