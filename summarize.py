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
        
        # Build prompt
        prompt = _build_prompt(items, goals_suggestions)
        
        # Inference
        response = llm(
            prompt,
            max_tokens=2048,
            temperature=0.3,
            stop=["</s>", "Human:", "Assistant:"]
        )
        
        output = response["choices"][0]["text"].strip()
        return output
        
    except ImportError:
        logger.error("llama-cpp-python not installed")
        return _summarize_fallback(items, goals_suggestions)
    except Exception as e:
        logger.error(f"Llama-cpp inference failed: {e}")
        return _summarize_fallback(items, goals_suggestions)


def _build_prompt(items: list[Item], goals_suggestions: str | None) -> str:
    """Build summarization prompt."""
    # Group by source, weather first
    weather_items = [it for it in items if it.source == "weather"]
    other_items = [it for it in items if it.source != "weather"]
    
    # Build item list
    item_lines = []
    
    if weather_items:
        item_lines.append("## Weather")
        for item in weather_items:
            item_lines.append(f"- {item.title}: {item.summary}")
    
    # Group other items by source
    sources = {}
    for item in other_items:
        if item.source not in sources:
            sources[item.source] = []
        sources[item.source].append(item)
    
    for source_name, source_items in sources.items():
        item_lines.append(f"\n## {source_name.title()}")
        for item in source_items:
            url_part = f" ({item.url})" if item.url else ""
            item_lines.append(f"- {item.title}: {item.summary}{url_part}")
    
    items_text = "\n".join(item_lines)
    
    prompt = f"""You are a helpful assistant that summarizes daily briefings.

ITEMS TO SUMMARIZE:
{items_text}

INSTRUCTIONS:
- Summarize ONLY the provided items above
- Do NOT add facts, invent numbers, or include information not in the items
- Group by source (weather first, then others)
- Keep each item to one line
- Use markdown format
- Be concise and clear

Write the briefing summary:"""
    
    return prompt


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
