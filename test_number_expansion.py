#!/usr/bin/env python3
"""Test number expansion for TTS."""
import sys
from pathlib import Path

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import spoken

test_cases = [
    ("Temperature: 4.0°C", "four degrees Celsius"),
    ("Low of -1.0°C", "minus 1.0 degrees Celsius"),
    ("High of 68°F", "68 degrees Fahrenheit"),
    ("20°C expected", "20 degrees Celsius"),
    ("Accuracy of 95%", "95 percent"),
    ("Reduced by 10,000x", "10 thousand times"),
    ("Using 10K+ examples", "10 thousand plus examples"),
    ("Population: 1M+", "1 million plus"),
]

print("=" * 80)
print("NUMBER EXPANSION TESTS")
print("=" * 80)
print()

all_passed = True

for original, expected_contains in test_cases:
    expanded = spoken._expand_numbers_for_speech(original)
    # Check if key terms from expected are in the result
    key_terms = expected_contains.lower().split()
    matches = all(term in expanded.lower() for term in key_terms if term not in ['of', 'by', 'to'])
    
    status = "✅" if matches else "❌"
    if not matches:
        all_passed = False
    
    print(f"{status} Input:    {original}")
    print(f"   Output:   {expanded}")
    print(f"   Expected: {expected_contains}")
    print()

print("=" * 80)
if all_passed:
    print("✅ ALL NUMBER EXPANSION TESTS PASSED")
else:
    print("❌ SOME TESTS FAILED")
print("=" * 80)
