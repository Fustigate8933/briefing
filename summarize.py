"""Summarizer: compress items to briefing text."""
import logging
from typing import Any

from sources import Item


logger = logging.getLogger(__name__)


def summarize(
    items: list[Item], 
    goals_suggestions: str | None, 
    cfg: dict,
    today_str: str = None
) -> str:
    """Generate briefing summary from items.
    
    v1: llama-cpp-python load-infer-exit backend.
    v2: DeepSeek API backend (OpenAI-compatible).
    Backend is swappable by changing this function.
    
    Args:
        items: List of items to summarize
        goals_suggestions: Optional goals/suggestions (v1: unused)
        cfg: Configuration dict
        today_str: Formatted date string for greeting (e.g., "January 10, 2025")
    """
    model_cfg = cfg.get("model", {})
    backend = model_cfg.get("backend", "llama-cpp")
    
    # Sparse-day guard: if only weather items, generate in code without LLM
    non_weather_items = [it for it in items if it.source != "weather"]
    if len(non_weather_items) == 0:
        logger.info("Sparse day detected (weather only), using deterministic output")
        return _summarize_fallback(items, goals_suggestions, today_str)
    
    if backend == "deepseek":
        return _summarize_deepseek(items, goals_suggestions, model_cfg, today_str)
    elif backend == "llama-cpp":
        return _summarize_llama_cpp(items, goals_suggestions, model_cfg, today_str)
    else:
        logger.warning(f"Unknown backend '{backend}', using fallback")
        return _summarize_fallback(items, goals_suggestions, today_str)


def _summarize_llama_cpp(
    items: list[Item],
    goals_suggestions: str | None,
    model_cfg: dict,
    today_str: str = None
) -> str:
    """Llama-cpp-python backend: load-infer-exit."""
    try:
        from llama_cpp import Llama
        
        gguf_path = model_cfg.get("gguf_path")
        n_gpu_layers = model_cfg.get("n_gpu_layers", -1)
        n_ctx = model_cfg.get("n_ctx", 8192)
        
        if not gguf_path:
            logger.error("No gguf_path in config")
            return _summarize_fallback(items, goals_suggestions, today_str)
        
        # Load model
        logger.info(f"Loading model from {gguf_path}")
        llm = Llama(
            model_path=gguf_path,
            n_gpu_layers=n_gpu_layers,
            n_ctx=n_ctx,
            verbose=False
        )
        
        # Build messages for chat format
        messages, links_section = _build_chat_messages(items, goals_suggestions, today_str)
        
        # Inference using chat completion (applies proper chat template)
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=2048,
            temperature=0.3
        )
        
        output = response["choices"][0]["message"]["content"].strip()
        
        # Append links section built by code
        if links_section:
            output = output + "\n\n" + links_section
        
        return output
        
    except ImportError:
        logger.error("llama-cpp-python not installed")
        import sys
        print("WARNING: llama-cpp unavailable — delivering UN-summarized raw items; check you're on the shared venv", file=sys.stderr)
        return _summarize_fallback(items, goals_suggestions, today_str)
    except Exception as e:
        logger.error(f"Llama-cpp inference failed: {e}")
        return _summarize_fallback(items, goals_suggestions, today_str)


def _summarize_deepseek(
    items: list[Item],
    goals_suggestions: str | None,
    model_cfg: dict,
    today_str: str = None
) -> str:
    """DeepSeek API backend: OpenAI-compatible endpoint."""
    import os
    import time
    
    try:
        from openai import OpenAI
        
        # Get API key from environment
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            logger.error("DEEPSEEK_API_KEY not found in environment")
            logger.warning("Falling back to deterministic formatting")
            return _summarize_fallback(items, goals_suggestions, today_str)
        
        # Get model from config
        model = model_cfg.get("deepseek_model", "deepseek-chat")
        
        # Initialize DeepSeek client (OpenAI-compatible)
        client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com"
        )
        
        # Build messages for chat format
        messages, links_section = _build_chat_messages(items, goals_suggestions, today_str)
        
        # API call with timing
        logger.info(f"Calling DeepSeek API with model {model}")
        start_time = time.time()
        
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=2048,
            temperature=0.3
        )
        
        elapsed = time.time() - start_time
        logger.info(f"DeepSeek API call completed in {elapsed:.2f}s")
        
        output = response.choices[0].message.content.strip()
        
        # Append links section built by code
        if links_section:
            output = output + "\n\n" + links_section
        
        return output
        
    except ImportError:
        logger.error("openai package not installed")
        logger.warning("Falling back to deterministic formatting")
        return _summarize_fallback(items, goals_suggestions, today_str)
    except Exception as e:
        logger.error(f"DeepSeek API call failed: {e}")
        logger.warning("Falling back to deterministic formatting")
        return _summarize_fallback(items, goals_suggestions, today_str)


def _build_chat_messages(items: list[Item], goals_suggestions: str | None, today_str: str = None) -> tuple[list[dict], str]:
    """Build chat messages for summarization.
    
    Returns:
        (messages, links_section): Chat messages for model and links section to append
    """
    from datetime import datetime
    
    # Determine time of day for greeting
    hour = datetime.now().hour
    if hour < 12:
        greeting_time = "morning"
    elif hour < 18:
        greeting_time = "afternoon"
    else:
        greeting_time = "evening"
    
    # Format date for greeting
    if today_str is None:
        today_str = datetime.now().strftime("%B %d, %Y")
    
    # Build greeting line in CODE (never let the model generate the date)
    greeting_line = f"Good {greeting_time} Ian, here's your briefing for {today_str}."
    
    # Group by source, weather first
    weather_items = [it for it in items if it.source == "weather"]
    other_items = [it for it in items if it.source != "weather"]
    
    # Build item list as plain data (no URLs inline — model should not see them)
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
            # NO URLs in the data given to the model
            # Trim long summaries (especially arXiv abstracts)
            summary = item.summary
            if len(summary) > 200:
                summary = summary[:197] + "..."
            item_lines.append(f"{item.title}: {summary}")
        item_lines.append("")
    
    items_text = "\n".join(item_lines)
    
    # Build links section in CODE (not by the model)
    links_lines = ["## Links"]
    links_lines.append("")  # blank line
    
    # Add all items with URLs
    for item in items:
        if item.url:
            links_lines.append(f"- [{item.title}]({item.url})")
    
    links_section = "\n".join(links_lines) if any(item.url for item in items) else ""
    
    system_msg = f"""You are a morning briefing assistant. Your task is to write a warm, conversational daily briefing from provided data.

=== ABSOLUTE GROUNDING RULE ===
You may ONLY mention companies, products, papers, events, technologies, or news items that EXPLICITLY APPEAR in the data below.

Do NOT mention any entity, story, or detail that is not in the provided input.

If the data is sparse, write a SHORT briefing. NEVER fill space with invented or remembered news.

=== CRITICAL RULES ===

1. The first line of your output MUST be EXACTLY this greeting (copy it verbatim, do not change the date):
   {greeting_line}

2. After the greeting, write in a natural, conversational tone — as if catching up a friend. Group related items into flowing prose paragraphs, NOT bullet lists. For example:
   "The big story today is Zelenskyy urging the US to keep troops in Europe. Meanwhile, Rome just opened the ruins of a gladiator training school."

3. HONESTY CONSTRAINT - ZERO TOLERANCE FOR HALLUCINATION:
   You may ONLY restate what the provided data actually says. Do NOT invent:
   - Facts, numbers, or details not in the data
   - Companies, products, technologies, or events not in the data
   - Significance or importance ("this is huge", "experts are calling this a breakthrough")
   - Opinions or editorial commentary
   - Connections or implications beyond what's stated
   If an item has only a title, restate the title conversationally — do not embellish.
   FORBIDDEN examples: mentioning "HashiCorp got breached" when it's not in the data, "DeepMind released X" when not stated, or any company/technology not in the input.

4. Do NOT include URLs or links in your prose. Links will be added separately at the end.

5. Group by theme naturally (weather first, then general news, tech/AI, research) but as readable prose, not rigid sections.

6. Do NOT add meta-commentary like "Here is your briefing" or "All items summarized".

7. Keep it warm, focused, and factually grounded.

Remember: If a company, product, technology, or story is NOT in the input data below, you MUST NOT mention it."""
    
    user_msg = f"""Here is today's data to summarize:

{items_text}

Write the briefing (starting with the exact greeting line specified in the system message):"""
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg}
    ]
    
    return messages, links_section


def _summarize_fallback(items: list[Item], goals_suggestions: str | None, today_str: str = None) -> str:
    """Fallback: simple formatting without LLM."""
    from datetime import datetime
    
    if today_str is None:
        today_str = datetime.now().strftime("%B %d, %Y")
    
    hour = datetime.now().hour
    if hour < 12:
        greeting_time = "morning"
    elif hour < 18:
        greeting_time = "afternoon"
    else:
        greeting_time = "evening"
    
    lines = [f"Good {greeting_time} Ian, here's your briefing for {today_str}.\n\n"]
    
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
            lines.append(f"- {item.title}: {item.summary}\n")
    
    if goals_suggestions:
        lines.append(f"\n## Today's Focus\n{goals_suggestions}\n")
    
    # Add links section
    links_items = [item for item in items if item.url]
    if links_items:
        lines.append("\n## Links\n\n")
        for item in links_items:
            lines.append(f"- [{item.title}]({item.url})\n")
    
    return "".join(lines)
