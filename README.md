# Briefing

A proactive daily-briefing agent. It runs once a day, gathers from several independent sources, summarizes with a local model, delivers the result, and records what it showed so it never repeats itself.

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

## Setup

See [SPEC.md](SPEC.md) for the full design and architecture.
