# Briefing

A proactive daily-briefing agent. It runs once a day, gathers from several independent sources, summarizes with a local model, delivers the result (terminal, markdown, LINE, and TTS audio), and records what it showed so it never repeats itself.

## Features

- **Multiple sources**: Weather, Hacker News, AI lab blogs, arXiv, Guardian news
- **Local LLM summarization**: Uses llama-cpp-python with a local GGUF model (e.g., Qwen 2.5)
- **Multiple delivery channels**:
  - Terminal output
  - Markdown file (saved to `briefings/`)
  - LINE Messaging API
  - **TTS audio** (Kokoro voice synthesis to local audio file)
- **Deduplication**: Tracks seen items in SQLite to avoid repeats

## Running

This tool requires the shared venv at `/mnt/ianch-Secondary/Programming/.venv` (Python 3.12 with CUDA-enabled llama-cpp-python).

The venv is auto-activated by direnv when you `cd` into the `/mnt/ianch-Secondary/Programming/` tree.

**Manual run:**
```bash
/mnt/ianch-Secondary/Programming/.venv/bin/python briefing.py
```

**Cron setup:**

Do NOT rely on direnv in cron. Use the full venv path:

```
0 7 * * * cd /mnt/ianch-Secondary/Programming/proactive_agents/briefing && /mnt/ianch-Secondary/Programming/.venv/bin/python briefing.py >> /mnt/ianch-Secondary/Programming/proactive_agents/briefing/state/cron.log 2>&1
```

Logs will be written to `state/cron.log` (gitignored).

## TTS Audio Output

The TTS deliverer generates a spoken-friendly audio briefing using Kokoro voice synthesis.

**Requirements:**
- Kokoro 0.9.4+ installed in the shared venv
- `soundfile` and `torch` packages
- `espeak-ng` system package (phonemizer backend)
- `ffmpeg` and `ffprobe` (for wav→m4a conversion)

**Configuration** (in `config.toml`):
```toml
[deliver]
enabled = ["terminal", "markdown_file", "line", "tts", "line_audio"]

[tts]
voice = "af_heart"  # Kokoro voice ID
output_dir = "briefings/audio"  # Local output directory
format = "wav"  # Audio format

[audio_host]
repo = "Fustigate8933/briefing"  # GitHub repo for release hosting
release_tag = "daily-audio"  # Release tag for audio assets
```

**Output:**
- Audio files are written to `briefings/audio/<date>.wav` and converted to `.m4a`
- The TTS deliverer generates a clean spoken script (no URLs, markdown, or awkward symbols)
- LINE audio deliverer uploads the m4a to a GitHub release (tag `daily-audio`) and pushes an audio message to LINE

**Environment variables** (in `.env`):
- `GITHUB_PAT`: Personal access token with repo scope (for release asset uploads)
- `LINE_CHANNEL_ACCESS_TOKEN`: LINE bot token
- `LINE_USER_ID`: LINE user ID for push messages

**Security:** Audio files are hosted as GitHub release assets (NOT committed to git). The `.gitignore` blocks all audio files to prevent accidental commits.

## Setup

See [SPEC.md](SPEC.md) for the full design and architecture.
