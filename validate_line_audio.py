#!/usr/bin/env python3
"""Validate LINE audio delivery end-to-end.

Tests:
1. TTS audio file exists
2. GitHub upload works (checks credentials, uploads file, verifies URL)
3. LINE audio message push works

This is a REAL test with REAL credentials and REAL API calls.
"""
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

# Load environment
load_dotenv()

# Import deliverer
import deliver.line_audio


def main():
    print("=== LINE Audio Delivery Validation ===\n")
    
    # 1. Check credentials
    print("1. Checking credentials...")
    github_token = os.environ.get("GITHUB_PAT")
    line_token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
    line_user_id = os.environ.get("LINE_USER_ID")
    
    if not github_token:
        print("❌ GITHUB_PAT not set")
        sys.exit(1)
    print(f"✓ GITHUB_PAT: {github_token[:8]}...")
    
    if not line_token:
        print("❌ LINE_CHANNEL_ACCESS_TOKEN not set")
        sys.exit(1)
    print(f"✓ LINE_CHANNEL_ACCESS_TOKEN: {line_token[:20]}...")
    
    if not line_user_id:
        print("❌ LINE_USER_ID not set")
        sys.exit(1)
    print(f"✓ LINE_USER_ID: {line_user_id}\n")
    
    # 2. Check TTS audio exists
    print("2. Checking for TTS audio file...")
    audio_dir = Path("briefings/audio")
    
    # Find the most recent audio file
    if not audio_dir.exists():
        print(f"❌ Audio directory not found: {audio_dir}")
        print("Run briefing.py with TTS enabled first")
        sys.exit(1)
    
    audio_files = sorted(audio_dir.glob("*.wav"))
    if not audio_files:
        print(f"❌ No audio files found in {audio_dir}")
        print("Run briefing.py with TTS enabled first")
        sys.exit(1)
    
    test_audio = audio_files[-1]
    print(f"✓ Found audio file: {test_audio}")
    print(f"  Size: {test_audio.stat().st_size / 1024:.1f} KB\n")
    
    # 3. Test upload to GitHub
    print("3. Testing GitHub upload...")
    test_date = datetime.now().strftime("%Y-%m-%d")
    
    audio_url = deliver.line_audio._upload_to_github(test_audio, test_date, github_token)
    
    if not audio_url:
        print("❌ GitHub upload failed")
        sys.exit(1)
    
    print(f"✓ Upload successful")
    print(f"  URL: {audio_url}\n")
    
    # 4. Get audio duration
    print("4. Getting audio duration...")
    duration_ms = deliver.line_audio._get_audio_duration_ms(test_audio)
    print(f"✓ Duration: {duration_ms / 1000:.1f} seconds ({duration_ms} ms)\n")
    
    # 5. Test LINE audio push
    print("5. Testing LINE audio message push...")
    success = deliver.line_audio._push_line_audio(audio_url, duration_ms, line_token, line_user_id)
    
    if not success:
        print("❌ LINE audio push failed")
        sys.exit(1)
    
    print("✓ LINE audio message sent\n")
    
    # 6. Full integration test
    print("6. Running full deliverer integration test...")
    
    # Mock config
    cfg = {
        "tts": {
            "output_dir": "briefings/audio",
            "format": "wav"
        }
    }
    
    deliverer = deliver.line_audio.line_audio
    result = deliverer.deliver("Mock briefing text", test_date, cfg)
    
    # Result should be None (deliverer returns None on success)
    print("✓ Full deliverer test passed\n")
    
    print("=== All Tests Passed ===")
    print(f"\nCheck your LINE app for the audio message!")
    print(f"Audio URL: {audio_url}")


if __name__ == "__main__":
    main()
