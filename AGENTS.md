# Agent Instructions

## Running the tool

This tool requires the shared venv at `/mnt/ianch-Secondary/Programming/.venv` (Python 3.12 with CUDA-enabled llama-cpp-python 0.3.38).

The venv is auto-activated by direnv when you `cd` into the `/mnt/ianch-Secondary/Programming/` tree.

**Manual run:**
```bash
/mnt/ianch-Secondary/Programming/.venv/bin/python briefing.py
```

**Cron setup (do NOT rely on direnv in cron):**
```
0 7 * * * cd /mnt/ianch-Secondary/Programming/proactive_agents/briefing && /mnt/ianch-Secondary/Programming/.venv/bin/python briefing.py >> /mnt/ianch-Secondary/Programming/proactive_agents/briefing/state/cron.log 2>&1
```

## Dependencies

The shared venv must have:
- `llama-cpp-python` (with CUDA support)
- `httpx`
- `feedparser`
- `python-dotenv`
- `kokoro` (0.9.4+, for TTS audio generation)
- `soundfile` and `torch` (TTS dependencies)
- System: `espeak-ng` (phonemizer backend for Kokoro)

## TTS Audio

TTS deliverer writes local audio files to `briefings/audio/<date>.wav` using Kokoro voice synthesis (default: af_heart). Voice configurable in `config.toml`. Requires kokoro + soundfile + torch in shared venv and espeak-ng system package. Cron already uses venv python so kokoro is available.

## Conventions

**Sources:**
- Sources return `[]` on failure; never raise exceptions
- Never invent or add items not from the actual fetch

**Summarizer:**
- Must never invent facts, numbers, or news items
- Summarize ONLY the provided items

## Security

Never commit:
- `.env` (contains LINE token)
- `state/` (database, logs)
- `*.gguf` (model files)
- `briefings/` (markdown and audio output files)
