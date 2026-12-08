#!/usr/bin/env python3
"""Simple validation test for TTS feature.

Runs briefing normally and reports on TTS output.
Does NOT modify the real database.
"""
import sys
from pathlib import Path

project_root = Path(__file__).parent

print("=== TTS Feature Validation ===")
print()
print("This will run a real briefing with TTS enabled.")
print("It will use the actual database and fetch real sources.")
print()

# Check dependencies first
print("Checking dependencies...")
try:
    import kokoro
    print("  ✓ kokoro installed")
except ImportError as e:
    print(f"  ✗ kokoro not available: {e}")
    print("    Install: pip install kokoro")
    sys.exit(1)

try:
    import soundfile
    print("  ✓ soundfile installed")
except ImportError as e:
    print(f"  ✗ soundfile not available: {e}")
    print("    Install: pip install soundfile")
    sys.exit(1)

try:
    import torch
    print("  ✓ torch installed")
except ImportError as e:
    print(f"  ✗ torch not available: {e}")
    sys.exit(1)

import shutil
espeak = shutil.which("espeak-ng")
if espeak:
    print(f"  ✓ espeak-ng found at {espeak}")
else:
    print("  ✗ espeak-ng not found (required by kokoro)")
    sys.exit(1)

print()
print("All dependencies satisfied. Running briefing...")
print()
print("=" * 60)
print()

# Run briefing
sys.path.insert(0, str(project_root))
import briefing

try:
    briefing.main()
except Exception as e:
    print(f"\n✗ Briefing failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print()
print("=" * 60)
print("VALIDATION COMPLETE")
print("=" * 60)
print()

# Check for audio output
audio_dir = project_root / "briefings" / "audio"
if audio_dir.exists():
    audio_files = list(audio_dir.glob("*.wav"))
    print(f"Audio files in {audio_dir}:")
    if audio_files:
        # Sort by modification time, most recent first
        audio_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        latest = audio_files[0]
        size = latest.stat().st_size
        # Estimate duration (WAV: ~24kHz * 2 bytes/sample + 44 byte header)
        audio_bytes = max(0, size - 44)
        duration_est = audio_bytes / (24000 * 2)
        
        print(f"  Latest: {latest.absolute()}")
        print(f"  Size: {size:,} bytes")
        print(f"  Est. duration: {duration_est:.1f}s")
        print()
        
        # Try to show the spoken script from logs
        # The briefing.py logs "Generating spoken script for TTS..."
        # but doesn't print the actual text. Let's mention that.
        print("Note: Spoken script content is generated but not logged.")
        print("      To verify, listen to the audio file or check the code flow.")
    else:
        print("  (no .wav files found)")
else:
    print(f"Audio directory not found: {audio_dir}")
    print("TTS may have failed or been skipped.")

print()
print("To play the audio:")
print(f"  mpv {audio_dir / '*.wav'}")
print("  # or")
print(f"  ffplay {audio_dir / '*.wav'}")
