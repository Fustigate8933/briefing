#!/usr/bin/env python3
"""Test TTS failure path - verify it fails gracefully without crashing."""
import sys
from pathlib import Path

project_root = Path(__file__).parent

print("=== Testing TTS Failure Path ===")
print()
print("Temporarily simulating kokoro import failure...")
print()

# Monkeypatch to simulate kokoro import failure
import builtins
real_import = builtins.__import__

def mock_import(name, *args, **kwargs):
    if name == "kokoro":
        raise ImportError("Simulated kokoro import failure")
    return real_import(name, *args, **kwargs)

builtins.__import__ = mock_import

# Now import and test
sys.path.insert(0, str(project_root))
from deliver import tts

# Test the deliverer
print("Testing TTS deliverer with mocked import failure...")
cfg = {
    "tts": {
        "voice": "af_heart",
        "output_dir": "briefings/audio",
        "format": "wav"
    },
    "_spoken_script": "Test spoken script"
}

result = tts.tts.deliver("Test briefing", "2026-12-08-test", cfg)

if result is None:
    print("✓ TTS deliverer returned None on import failure (correct)")
    print("✓ No exception raised - other deliverers would continue")
    print()
    print("SUCCESS: TTS fails safely without crashing")
else:
    print(f"✗ Unexpected result: {result}")
    sys.exit(1)

# Restore import
builtins.__import__ = real_import
