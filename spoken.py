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
    
    # Group items by source type (content-rich vs headline-only)
    weather_items = [it for it in items if it.source == "weather"]
    guardian_items = [it for it in items if it.source == "guardian"]
    arxiv_items = [it for it in items if it.source == "arxiv"]
    lab_blog_items = [it for it in items if it.source == "lab_blogs"]
    headline_only = [it for it in items if it.source in ("hackernews", "hackernews_ai")]
    
    # Build structured data for the model
    item_data = []
    
    if weather_items:
        item_data.append("[Weather - full summary provided]")
        for item in weather_items:
            item_data.append(f"  {item.title}: {item.summary}")
        item_data.append("")
    
    if guardian_items:
        item_data.append("[The Guardian - real summaries provided, narrate what each story is about]")
        for item in guardian_items:
            # Guardian has real trailText/standfirst
            summary = item.summary if item.summary else "(no summary)"
            item_data.append(f"  Title: {item.title}")
            item_data.append(f"  Summary: {summary}")
        item_data.append("")
    
    if arxiv_items:
        item_data.append("[arXiv papers - abstracts provided, explain what each paper does in ONE plain spoken sentence]")
        for item in arxiv_items:
            # arXiv has full abstract
            abstract = item.summary if item.summary else "(no abstract)"
            item_data.append(f"  Title: {item.title}")
            item_data.append(f"  Abstract: {abstract}")
        item_data.append("")
    
    if lab_blog_items:
        item_data.append("[AI Lab Blogs - summaries provided, narrate what was announced]")
        for item in lab_blog_items:
            summary = item.summary if item.summary else "(no summary)"
            item_data.append(f"  Title: {item.title}")
            item_data.append(f"  Summary: {summary}")
        item_data.append("")
    
    if headline_only:
        item_data.append("[Headlines only - NO content available, just state the headline conversationally]")
        for item in headline_only:
            # Strip points/metadata from HN summaries
            title = item.title
            # Do NOT include summary for headline-only items
            item_data.append(f"  Headline: {title}")
        item_data.append("")
    
    items_text = "\n".join(item_data)
    
    system_msg = f"""You are a morning briefing assistant creating a SPOKEN audio script for text-to-speech synthesis.

CRITICAL RULES FOR SPOKEN AUDIO:

1. The first line MUST be EXACTLY this greeting (copy verbatim):
   {greeting_line}

2. NARRATE conversationally like a friend catching Ian up over coffee:
   - DO NOT list items one by one
   - DO NOT say "Title:" or read in list format
   - DO connect items with natural transitions
   - Group by theme: start with weather, then news/tech, then research
   - Example good narration: "The biggest thing in tech today is that HashiCorp got breached. On Linux, there's a newly disclosed issue where unprivileged users can hijack TCP ports. On the research side, DeepMind put out CellGemma for predicting cell responses in cancer research."

3. NEVER include:
   - Vote counts, points, or upvote numbers (NEVER say "269 points" or any point counts)
   - URLs or web addresses
   - Markdown formatting symbols
   - Abbreviations without expansion
   - Meta-commentary about the briefing

4. For each source type:
   - Weather: narrate the conditions naturally
   - Guardian stories: tell Ian what each story is ABOUT using the provided summary
   - arXiv papers: explain what the paper does in ONE plain spoken sentence from the abstract
   - Lab blog posts: say what was announced using the provided summary
   - Headlines only (if any): just state the headline conversationally, do NOT invent details

5. HONESTY: Only restate what the data provides. Do NOT invent facts, details, significance, or opinions.
   - For headline-only items: just phrase the headline naturally and move on
   - For items with summaries/abstracts: use that content to explain what it's about
   - NEVER fabricate detail that isn't in the provided data

6. Keep sentences short (10-15 words). Expand numbers for speech. Total length: 2-3 minutes spoken.

This is an AUDIO script - narrate what happened, don't read a list."""
    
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
