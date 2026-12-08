"""Generate spoken-friendly script from briefing items for TTS.

The TTS deliverer needs clean, natural speech text without markdown formatting,
URLs, or symbols that sound awkward when spoken aloud.
"""
import logging
import re
from datetime import datetime

from sources import Item

logger = logging.getLogger(__name__)


def generate_spoken_script(
    items: list[Item],
    cfg: dict,
    today_str: str = None
) -> str:
    """Generate a spoken-friendly script from items using the LLM.
    
    Takes the same approach as summarize.py but with a prompt focused on
    producing clean spoken text: no URLs, no markdown, expanded abbreviations,
    short sentences suitable for TTS.
    
    Args:
        items: List of items to convert to speech
        cfg: Configuration dict (contains model config)
        today_str: Formatted date string (e.g., "January 10, 2025")
    
    Returns:
        Spoken-friendly text suitable for TTS synthesis
    """
    model_cfg = cfg.get("model", {})
    backend = model_cfg.get("backend", "llama-cpp")
    
    if backend == "llama-cpp":
        return _generate_llama_cpp(items, model_cfg, today_str)
    else:
        logger.warning(f"Unknown backend '{backend}', using fallback")
        return _generate_fallback(items, today_str)


def _generate_llama_cpp(
    items: list[Item],
    model_cfg: dict,
    today_str: str = None
) -> str:
    """Generate spoken script using llama-cpp backend."""
    try:
        from llama_cpp import Llama
        
        gguf_path = model_cfg.get("gguf_path")
        n_gpu_layers = model_cfg.get("n_gpu_layers", -1)
        n_ctx = model_cfg.get("n_ctx", 8192)
        
        if not gguf_path:
            logger.error("No gguf_path in config")
            return _generate_fallback(items, today_str)
        
        # Load model
        logger.info(f"Loading model for spoken script generation")
        llm = Llama(
            model_path=gguf_path,
            n_gpu_layers=n_gpu_layers,
            n_ctx=n_ctx,
            verbose=False
        )
        
        # Build messages for spoken script
        messages = _build_spoken_messages(items, today_str)
        
        # Inference
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=1536,  # Shorter than written briefing
            temperature=0.3
        )
        
        output = response["choices"][0]["message"]["content"].strip()
        
        # Strip any markdown that might have leaked through
        output = _clean_markdown(output)
        
        return output
        
    except ImportError:
        logger.error("llama-cpp-python not installed")
        return _generate_fallback(items, today_str)
    except Exception as e:
        logger.error(f"Spoken script generation failed: {e}")
        return _generate_fallback(items, today_str)


def _build_spoken_messages(items: list[Item], today_str: str = None) -> list[dict]:
    """Build chat messages for spoken script generation."""
    
    # Determine greeting
    hour = datetime.now().hour
    if hour < 12:
        greeting_time = "morning"
    elif hour < 18:
        greeting_time = "afternoon"
    else:
        greeting_time = "evening"
    
    if today_str is None:
        today_str = datetime.now().strftime("%B %d, %Y")
    
    # Build greeting in CODE (never let model generate date)
    greeting_line = f"Good {greeting_time} Ian, here's your briefing for {today_str}."
    
    # Group items by source
    weather_items = [it for it in items if it.source == "weather"]
    other_items = [it for it in items if it.source != "weather"]
    
    # Build item list as plain data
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
            # Trim long summaries
            summary = item.summary
            if len(summary) > 200:
                summary = summary[:197] + "..."
            item_lines.append(f"{item.title}: {summary}")
        item_lines.append("")
    
    items_text = "\n".join(item_lines)
    
    system_msg = f"""You are a morning briefing assistant creating a SPOKEN audio script for text-to-speech synthesis.

CRITICAL RULES FOR SPOKEN AUDIO:

1. The first line MUST be EXACTLY this greeting (copy verbatim):
   {greeting_line}

2. Write in short, clear, natural spoken sentences. This will be READ ALOUD by TTS software.
   - Use conversational, flowing prose (not bullet points)
   - Keep sentences short (10-15 words ideal)
   - Use simple, clear language
   - Group related items into brief paragraphs

3. NEVER include:
   - URLs or web addresses
   - Markdown formatting symbols (no #, *, -, [], (), |)
   - Abbreviations without expansion (write "ten thousand plus" not "10K+")
   - Technical symbols that sound awkward ("two point eight degrees" not "2.8°C")
   - Meta-commentary about the briefing itself

4. DO expand for speech:
   - Numbers: "2.8" → "two point eight"
   - Large numbers: "10K" → "ten thousand"
   - Percents: "40%" → "forty percent"
   - Degrees: "68°F" → "sixty-eight degrees"
   - Dates: "Jan 10" → "January tenth"

5. HONESTY: Only restate what the data says. Do NOT invent facts, significance, or opinions.

6. Keep the total length suitable for a commute briefing (2-3 minutes when spoken).

This is an AUDIO script - imagine you're speaking directly to Ian over coffee."""
    
    user_msg = f"""Here is today's data to convert into a spoken briefing:

{items_text}

Write the spoken script (starting with the exact greeting line specified):"""
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg}
    ]
    
    return messages


def _clean_markdown(text: str) -> str:
    """Remove any markdown formatting that leaked through."""
    # Remove markdown headers
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    
    # Remove markdown links [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    
    # Remove markdown bold/italic
    text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^\*]+)\*', r'\1', text)
    text = re.sub(r'__([^_]+)__', r'\1', text)
    text = re.sub(r'_([^_]+)_', r'\1', text)
    
    # Remove bullet points at line start
    text = re.sub(r'^\s*[-*]\s+', '', text, flags=re.MULTILINE)
    
    return text


def _generate_fallback(items: list[Item], today_str: str = None) -> str:
    """Fallback: simple spoken text without LLM."""
    
    if today_str is None:
        today_str = datetime.now().strftime("%B %d, %Y")
    
    hour = datetime.now().hour
    if hour < 12:
        greeting_time = "morning"
    elif hour < 18:
        greeting_time = "afternoon"
    else:
        greeting_time = "evening"
    
    lines = [f"Good {greeting_time} Ian, here's your briefing for {today_str}."]
    lines.append("")
    
    # Weather first
    weather_items = [it for it in items if it.source == "weather"]
    if weather_items:
        lines.append("Starting with weather.")
        for item in weather_items:
            # Clean up for speech
            summary = item.summary.replace("°C", " degrees").replace("°F", " degrees")
            lines.append(f"{item.title}: {summary}")
        lines.append("")
    
    # Group other items by source
    sources = {}
    for item in items:
        if item.source != "weather":
            if item.source not in sources:
                sources[item.source] = []
            sources[item.source].append(item)
    
    for source_name, source_items in sources.items():
        lines.append(f"From {source_name}:")
        for item in source_items:
            # Keep summary short for speech
            summary = item.summary
            if len(summary) > 100:
                summary = summary[:97] + "..."
            lines.append(f"{item.title}. {summary}")
        lines.append("")
    
    return " ".join(lines)
