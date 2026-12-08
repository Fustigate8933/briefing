"""Summarizer: compress items to briefing text."""
import logging
from typing import Any

from sources import Item


logger = logging.getLogger(__name__)


def summarize(
    items: list[Item], 
    goals_suggestions: str | None, 
    cfg: dict
) -> str:
    """Generate briefing summary from items.
    
    v1: llama-cpp-python load-infer-exit backend.
    Backend is swappable by changing this function.
    """
    model_cfg = cfg.get("model", {})
    backend = model_cfg.get("backend", "llama-cpp")
    
    if backend == "llama-cpp":
        return _summarize_llama_cpp(items, goals_suggestions, model_cfg)
    else:
        logger.warning(f"Unknown backend '{backend}', using fallback")
        return _summarize_fallback(items, goals_suggestions)


def _summarize_llama_cpp(
    items: list[Item],
    goals_suggestions: str | None,
    model_cfg: dict
) -> str:
    """Llama-cpp-python backend: load-infer-exit."""
    try:
        from llama_cpp import Llama
        
        gguf_path = model_cfg.get("gguf_path")
        n_gpu_layers = model_cfg.get("n_gpu_layers", -1)
        n_ctx = model_cfg.get("n_ctx", 8192)
        
        if not gguf_path:
            logger.error("No gguf_path in config")
            return _summarize_fallback(items, goals_suggestions)
        
        # Load model
        logger.info(f"Loading model from {gguf_path}")
        llm = Llama(
            model_path=gguf_path,
            n_gpu_layers=n_gpu_layers,
            n_ctx=n_ctx,
            verbose=False
        )
        
        # Build messages for chat format
        messages = _build_chat_messages(items, goals_suggestions)
        
        # Inference using chat completion (applies proper chat template)
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=2048,
            temperature=0.3
        )
        
        output = response["choices"][0]["message"]["content"].strip()
        return output
        
    except ImportError:
        logger.error("llama-cpp-python not installed")
        import sys
        print("WARNING: llama-cpp unavailable — delivering UN-summarized raw items; check you're on the shared venv", file=sys.stderr)
        return _summarize_fallback(items, goals_suggestions)
    except Exception as e:
        logger.error(f"Llama-cpp inference failed: {e}")
        return _summarize_fallback(items, goals_suggestions)


def _build_chat_messages(items: list[Item], goals_suggestions: str | None) -> list[dict]:
    """Build chat messages for summarization."""
    # Group by source, weather first
    weather_items = [it for it in items if it.source == "weather"]
    other_items = [it for it in items if it.source != "weather"]
    
    # Build item list as plain data (not pre-formatted markdown)
    item_lines = []
    
    if weather_items:
        item_lines.append("[Weather]")
        for item in weather_items:
            item_lines.append(f"{item.title}: {item.summary}")
        item_lines.append("")
    
    # Group other items by source
    sources = {}
    for item in other_items:
        if item.source not in sources:
            sources[item.source] = []
        sources[item.source].append(item)
    
    for source_name, source_items in sources.items():
        item_lines.append(f"[{source_name}]")
        for item in source_items:
            # Keep URL but don't pre-format with markdown bullets
            url_part = f" | {item.url}" if item.url else ""
            # Trim long summaries (especially arXiv abstracts)
            summary = item.summary
            if len(summary) > 200:
                summary = summary[:197] + "..."
            item_lines.append(f"{item.title}: {summary}{url_part}")
        item_lines.append("")
    
    items_text = "\n".join(item_lines)
    
    system_msg = """You are a morning briefing assistant. Your task is to write a concise daily briefing from provided data.

Rules:
- Begin with a short, warm greeting addressed to Ian (e.g., "Good morning Ian, here's your briefing for <date>.") — one sentence only
- Summarize ONLY the data provided; never invent facts, numbers, or news
- Output clean markdown with ## headings for each category
- Weather first, then tech/AI news, research, etc.
- One concise line per item (use - bullets)
- If a category has no items, omit it entirely
- Do NOT add meta-commentary like "All items have been summarized" or "Here is your briefing"
- Keep it tight and focused"""
    
    user_msg = f"""Here is today's data to summarize:

{items_text}

Write the markdown briefing:"""
    
    return [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg}
    ]


def _summarize_fallback(items: list[Item], goals_suggestions: str | None) -> str:
    """Fallback: simple formatting without LLM."""
    lines = ["# Daily Briefing\n"]
    
    # Weather first
    weather_items = [it for it in items if it.source == "weather"]
    if weather_items:
        lines.append("## Weather\n")
        for item in weather_items:
            lines.append(f"- {item.title}: {item.summary}\n")
    
    # Group other items by source
    sources = {}
    for item in items:
        if item.source != "weather":
            if item.source not in sources:
                sources[item.source] = []
            sources[item.source].append(item)
    
    for source_name, source_items in sources.items():
        lines.append(f"\n## {source_name.title()}\n")
        for item in source_items:
            url_part = f" - {item.url}" if item.url else ""
            lines.append(f"- {item.title}: {item.summary}{url_part}\n")
    
    if goals_suggestions:
        lines.append(f"\n## Today's Focus\n{goals_suggestions}\n")
    
    return "".join(lines)
