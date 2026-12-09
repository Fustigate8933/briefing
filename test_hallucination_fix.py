#!/usr/bin/env python3
"""Test hallucination fix: sparse day (weather only) vs full day."""
import sys
from pathlib import Path
from datetime import datetime

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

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

today_str = datetime.now().strftime("%B %d, %Y")

print("=" * 80)
print("CASE A: SPARSE DAY - WEATHER ONLY")
print("=" * 80)
print()
print("This is the CRITICAL regression test.")
print("The script MUST NOT mention any companies, products, or news not in the input.")
print()

# CASE A: Only weather (the hallucination case from the bug report)
sparse_items = [
    Item(
        id="weather_only",
        source="weather",
        title="San Francisco Weather",
        summary="Partly cloudy with a high of 68°F (20°C). Light winds from the west.",
        url=None,
        timestamp=None
    )
]

print(f"Input: {len(sparse_items)} item(s) - weather only")
print(f"Weather summary: {sparse_items[0].summary}")
print()
print("Generating spoken script...")
print()

sparse_script = spoken.generate_spoken_script(sparse_items, cfg, today_str)

print("-" * 80)
print("SPARSE DAY SCRIPT OUTPUT:")
print("-" * 80)
print(sparse_script)
print("-" * 80)
print()

# Verify no hallucination
hallucination_keywords = [
    "HashiCorp", "breach", "DeepMind", "CellGemma", "cancer", 
    "autonomous vehicle", "safety features", "TCP", "port hijacking",
    "AI", "model", "research", "announced", "released", "testing"
]

hallucinations_found = []
for keyword in hallucination_keywords:
    if keyword.lower() in sparse_script.lower():
        hallucinations_found.append(keyword)

if hallucinations_found:
    print(f"❌ HALLUCINATION DETECTED in sparse case!")
    print(f"   Found forbidden keywords: {', '.join(hallucinations_found)}")
    print()
else:
    print("✅ PASS: No hallucinated news in sparse case")
    print()

# Check it mentions weather
if "cloud" in sparse_script.lower() or "degree" in sparse_script.lower() or "68" in sparse_script:
    print("✅ PASS: Weather is mentioned")
else:
    print("⚠️  Warning: Weather may not be mentioned")
print()

# Check it acknowledges sparse day
if "quiet" in sparse_script.lower() or "not much" in sparse_script.lower():
    print("✅ PASS: Acknowledges quiet/sparse day")
else:
    print("⚠️  Note: Doesn't explicitly mention quiet day (acceptable if brief)")
print()

print("=" * 80)
print("CASE B: FULL DAY - MULTIPLE SOURCES")
print("=" * 80)
print()

# CASE B: Full set with multiple sources
full_items = [
    Item(
        id="weather_full",
        source="weather",
        title="San Francisco Weather",
        summary="Partly cloudy with a high of 68°F (20°C). Light winds from the west.",
        url=None,
        timestamp=None
    ),
    Item(
        id="guardian_1",
        source="guardian",
        title="Zelenskyy urges US to keep troops in Europe",
        summary="Ukrainian president warns that withdrawal would embolden Russia and destabilize NATO alliance.",
        url="https://theguardian.com/world/zelenskyy",
        timestamp="2026-12-08T09:00:00Z"
    ),
    Item(
        id="arxiv_1",
        source="arxiv",
        title="Efficient Fine-Tuning of Large Language Models via Low-Rank Adaptation",
        summary="We propose LoRA, a method that freezes pretrained model weights and injects trainable rank decomposition matrices into each layer, reducing trainable parameters by 10,000x while maintaining model quality.",
        url="https://arxiv.org/abs/2612.12345",
        timestamp="2026-12-08T08:30:00Z"
    ),
    Item(
        id="lab_blogs_1",
        source="lab_blogs",
        title="OpenAI Introduces GPT-4.5 with Multimodal Reasoning",
        summary="GPT-4.5 combines vision, audio, and text understanding in a single model, achieving state-of-the-art performance on reasoning benchmarks.",
        url="https://openai.com/research/gpt-4-5",
        timestamp="2026-12-08T07:00:00Z"
    )
]

print(f"Input: {len(full_items)} items")
for item in full_items:
    print(f"  [{item.source}] {item.title[:60]}...")
print()
print("Generating spoken script...")
print()

full_script = spoken.generate_spoken_script(full_items, cfg, today_str)

print("-" * 80)
print("FULL DAY SCRIPT OUTPUT:")
print("-" * 80)
print(full_script)
print("-" * 80)
print()

# Verify grounding: check that mentioned entities are from input
expected_entities = ["Zelenskyy", "Russia", "NATO", "LoRA", "GPT-4.5", "OpenAI"]
found_expected = []
for entity in expected_entities:
    if entity.lower() in full_script.lower():
        found_expected.append(entity)

if len(found_expected) >= 3:
    print(f"✅ PASS: Mentions expected entities from input: {', '.join(found_expected)}")
else:
    print(f"⚠️  Warning: Few expected entities mentioned: {', '.join(found_expected)}")
print()

# Verify no hallucinated entities that are NOT in the input
forbidden_full = [
    "HashiCorp", "breach", "DeepMind", "CellGemma", "cancer", 
    "autonomous vehicle", "TCP", "port hijacking", "Meta", "LLaMA"
]
forbidden_found = []
for keyword in forbidden_full:
    if keyword.lower() in full_script.lower():
        forbidden_found.append(keyword)

if forbidden_found:
    print(f"❌ HALLUCINATION DETECTED in full case!")
    print(f"   Found entities NOT in input: {', '.join(forbidden_found)}")
else:
    print("✅ PASS: No hallucinated entities (all content grounded in input)")
print()

# Check weather is included
if "cloud" in full_script.lower() or "degree" in full_script.lower() or "68" in full_script:
    print("✅ PASS: Weather is mentioned")
else:
    print("⚠️  Warning: Weather may not be mentioned")
print()

print("=" * 80)
print("SUMMARY")
print("=" * 80)
print()

if not hallucinations_found and not forbidden_found:
    print("✅✅ ALL TESTS PASSED - No hallucinations detected")
    print()
    print("The fix successfully prevents hallucination in both sparse and full cases.")
else:
    print("❌ TESTS FAILED - Hallucinations still present")
    print()
    if hallucinations_found:
        print(f"  Sparse case: {', '.join(hallucinations_found)}")
    if forbidden_found:
        print(f"  Full case: {', '.join(forbidden_found)}")
print()

# Check script lengths
print(f"Sparse script: {len(sparse_script)} chars, ~{len(sparse_script.split())} words")
print(f"Full script: {len(full_script)} chars, ~{len(full_script.split())} words")
print(f"Estimated speech times (150 wpm): {len(sparse_script.split()) / 150:.1f} min (sparse), {len(full_script.split()) / 150:.1f} min (full)")
print()
