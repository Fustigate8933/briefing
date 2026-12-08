# Briefing — v1 Spec

A **proactive daily-briefing agent**. Runs once a day (cron), gathers from several
independent sources, summarizes with a local model, delivers the result, and
records what it showed so it never repeats itself.

Location: `/mnt/ianch-Secondary/Programming/proactive_agents/briefing/`

---

## Design principles

1. **It's a fan-out/fan-in pipeline, not a graph.** Gather sources in parallel →
   summarize → deliver → record. Plain Python + `asyncio.gather`. No LangGraph in
   v1 (add it only if the goals/task loop later grows real cycles).
2. **Every source produces the same shape.** Adding a source = one new module;
   nothing else changes. One source failing must not kill the briefing.
3. **Load-infer-exit for the model.** No daemon. The summarizer loads a local GGUF,
   runs one call, returns, and the process exits. VRAM reclaimed immediately.
   It's a once-a-day batch job, so model load time (~10–30s) is irrelevant.
4. **Disk is the source of truth for "already seen."** SQLite, 30-day expiry.
5. **Every swappable thing sits behind an interface** (summarizer backend,
   delivery channel) so v2/v3 changes touch one file.

---

## File layout

```
proactive_agents/briefing/
  briefing.py            # entrypoint: gather → summarize → deliver → record
  config.toml            # location, item caps, model path, enabled sources/channels
  sources/
    __init__.py          # Source protocol + registry
    weather.py           # v1 — Open-Meteo, no key, no LLM
    hackernews.py        # v1 — HN API, no key
    guardian.py          # v2 — Guardian Open Platform (free key)
    # arxiv.py, stocks.py, nyt.py — later / dropped
  summarize.py           # v1 — llama-cpp-python, load-infer-exit, behind interface
  goals.py               # v2 — reads goals.md, LLM suggests next steps
  deliver/
    __init__.py          # Deliverer protocol + registry
    markdown_file.py     # v1 — dated .md under briefings/
    terminal.py          # v1 — print to stdout
    line.py              # v2 — LINE Messaging API push
    # tts.py             # v3 — audio, hosted URL for LINE
  store.py               # SQLite: seen_items + briefings; dedup + expiry
  state/
    briefing.db          # SQLite (gitignored)
    goals.md             # YOU edit by hand (CS336, agentic AI, C++, algo trading…)
  briefings/
    2026-12-08.md        # dated output files (gitignored)
```

Secrets (Guardian key, LINE token) come from **environment variables**, never
committed. `state/` and `briefings/` are gitignored.

---

## Core data shape

Every source returns a list of these. `id` is the dedup key and must be the
source's own **stable** id — never the title (titles get edited).

```python
@dataclass
class Item:
    id: str            # stable per-source id: HN item id, Guardian id, etc.
    source: str        # "hackernews" | "weather" | "guardian" | ...
    title: str
    summary: str       # abstract / body snippet / formatted value
    url: str | None
    timestamp: str | None   # ISO 8601 if the source gives one
```

Weather is a special case: it's always-fresh context, not a dedup'd "item". It
can still be an `Item` (so the summarizer sees it uniformly) but is **excluded
from dedup and from `seen_items`** (see store rules).

---

## Source interface

```python
# sources/__init__.py
class Source(Protocol):
    name: str
    dedup: bool                      # False for weather
    async def fetch(self, cfg) -> list[Item]: ...
```

Rules:
- `fetch` is async and self-contained; it may do HTTP.
- It must **not raise** out to the caller on normal failure — on error it logs and
  returns `[]`. One dead source degrades the briefing, never crashes it.
- It applies its own **item cap** from config (e.g. top 10 HN) before returning, so
  the summarizer prompt stays small and inside context.

### v1 sources

**weather.py** (`dedup = False`)
- Open-Meteo (`https://api.open-meteo.com/v1/forecast`), no key.
- Config: latitude, longitude, units.
- Returns a single `Item`: today's high/low, condition, precipitation chance.
- No LLM involved in producing it; the summarizer just passes it through.

**hackernews.py** (`dedup = True`)
- HN Firebase API: `topstories.json` → take first N ids → fetch each `item/{id}.json`.
- `id` = HN numeric id (stable). `url` = article url or HN discussion link.
- Cap: top 10 (config).

---

## Storage (`store.py`)

SQLite file `state/briefing.db`. Two tables.

```sql
CREATE TABLE IF NOT EXISTS seen_items (
  source        TEXT NOT NULL,
  item_id       TEXT NOT NULL,
  title         TEXT,
  url           TEXT,
  first_seen_at TEXT NOT NULL,     -- ISO 8601; drives expiry
  briefing_date TEXT,
  PRIMARY KEY (source, item_id)
);
CREATE INDEX IF NOT EXISTS idx_seen_first_seen ON seen_items(first_seen_at);

CREATE TABLE IF NOT EXISTS briefings (
  briefing_date TEXT PRIMARY KEY,
  generated_at  TEXT NOT NULL,
  item_count    INTEGER,
  path          TEXT,
  summary       TEXT
);
```

Functions:
- `unseen(items) -> list[Item]` — drop any `dedup` item whose `(source, id)` exists.
  Weather (`dedup=False`) passes through untouched and is never recorded.
- `record(items, briefing_date)` — insert the kept dedup'd items with
  `first_seen_at = now`.
- `record_briefing(date, generated_at, count, path, summary)`.
- `expire(days=30)` — `DELETE FROM seen_items WHERE first_seen_at < datetime('now','-30 days')`.

**Ordering rule (correctness):** run `expire()` **after** `unseen()` within a run,
so a 29-day-old item still dedups today and ages out tomorrow.

---

## Summarizer (`summarize.py`)

One function behind an interface so the backend is swappable:

```python
def summarize(items: list[Item], goals_suggestions: str | None, cfg) -> str: ...
```

v1 backend: **llama-cpp-python**, load-infer-exit.
- Loads a local GGUF (path in config, e.g. Qwen2.5-7B-Instruct or Llama-3.1-8B,
  Q4). ~5–6 GB VRAM, fits 12 GB with headroom.
- One call, then the process exits (no daemon). GPU layers configurable.
- Prompt discipline (critical for a small model): instruct it to **summarize only
  the provided items, add no facts, invent no numbers**, group by source, keep each
  item to one line, lead with weather. Items already contain the content, so this
  is extractive compression — well within a 7–8B model.
- Input is capped by per-source item limits, so the prompt stays inside context.

Output: a markdown string (the briefing body).

---

## Delivery interface

```python
# deliver/__init__.py
class Deliverer(Protocol):
    name: str
    def deliver(self, briefing_md: str, date: str, cfg) -> None: ...
```

### v1 deliverers
- **markdown_file.py** — write `briefings/<date>.md`. Return its path (stored in
  the `briefings` row).
- **terminal.py** — print to stdout (so a manual run shows the result immediately).

### later
- **line.py** (v2) — LINE Messaging API *push message* to your own user id, using a
  channel token from env. Plain text + links; mind the ~5k-char cap (split if
  needed). You must have added your own OA as a friend.
- **tts.py** (v3) — synthesize audio (local Piper or an API), host the mp3 at an
  HTTPS URL, send as a LINE audio message.

Enabled channels come from config; each runs independently (one failing channel
doesn't block the others).

---

## Goals (`goals.py`) — v2

- Reads `state/goals.md` (hand-edited: CS336, agentic AI, C++, algo trading, …).
- One LLM call: "for each goal, suggest one concrete next step." Output appended to
  the briefing under a **Today's focus** heading.
- v1: stateless (may repeat suggestions). If repetition annoys, later record
  suggestions in `seen_items` with `source='goal-suggestion'` (same 30-day pattern)
  so advice varies — but that's a later refinement, not v1.

---

## Entrypoint flow (`briefing.py`)

```
1. load config
2. items = await gather(*[s.fetch(cfg) for s in enabled_sources])   # parallel, failures → []
   flatten
3. fresh = store.unseen(items)            # weather passes through; dedup the rest
4. (v2) suggestions = goals.suggest(cfg)
5. body = summarize.summarize(fresh, suggestions, cfg)
6. date = today
   for d in enabled_deliverers: d.deliver(body, date, cfg)
7. store.record(fresh, date)
   store.record_briefing(date, now, len(fresh), md_path, body)
   store.expire(30)
```

Idempotency note: if a run dies before step 7, nothing is recorded, so the next run
re-shows the same items — acceptable and safe (better than recording items you
never delivered).

---

## config.toml (shape)

```toml
[location]
latitude = 0.0
longitude = 0.0
units = "metric"

[sources]
enabled = ["weather", "hackernews"]
hackernews_limit = 10

[model]
backend = "llama-cpp"
gguf_path = "/path/to/qwen2.5-7b-instruct-q4.gguf"
n_gpu_layers = -1          # all on GPU
n_ctx = 8192

[deliver]
enabled = ["terminal", "markdown_file"]
```

Secrets (`GUARDIAN_API_KEY`, `LINE_CHANNEL_TOKEN`, `LINE_USER_ID`) via env only.

---

## Build order

- **v1 (ship this first):** `store.py` + `sources/weather.py` + `sources/hackernews.py`
  + `summarize.py` (llama-cpp) + `deliver/terminal.py` + `deliver/markdown_file.py`
  + `briefing.py` + cron line. A complete proactive agent end to end.
- **v2:** `sources/guardian.py`; `goals.py` + `goals.md`; `deliver/line.py`.
- **v3:** `deliver/tts.py`; custom-topic sources (stocks via NewsAPI/GNews);
  event-driven triggers where polling is wasteful.

## Explicit non-goals / dropped
- **NYT** — dropped (subscription ≠ content API; and you don't read it).
- **X.com / Google search scraping** — dropped (paid/ToS/fragile); HN + Guardian
  substitute.
- **arXiv** — dropped for now; re-add as a one-file source when wanted.
- **WeChat delivery** — out (no viable personal-account API).
- **LangGraph** — not in v1.

## Validation (v1 done = )
- `python briefing.py` from a clean clone (deps installed, model path set) prints a
  briefing to terminal and writes `briefings/<date>.md`.
- Second run same day shows **no repeated HN items** (dedup works); weather refreshes.
- Killing mid-run records nothing (safe re-run).
- Cron entry runs it daily.
