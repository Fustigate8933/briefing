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
    
    # Sparse-day guard: if only weather items, generate in code without LLM
    non_weather_items = [it for it in items if it.source != "weather"]
    if len(non_weather_items) == 0:
        logger.info("Sparse day detected (weather only), using deterministic output")
        return _generate_fallback(items, today_str)
    
    if backend == "deepseek":
        return _generate_deepseek(items, model_cfg, today_str)
    elif backend == "llama-cpp":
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
        
        # Build messages for spoken script (or detect sparse day)
        messages = _build_spoken_messages(items, today_str)
        
        # If sparse day detected, use deterministic handling
        if messages is None:
            return _generate_sparse_day_script(items, today_str)
        
        # Inference
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=1536,  # Shorter than written briefing
            temperature=0.05  # Extremely low to reduce hallucination
        )
        
        output = response["choices"][0]["message"]["content"].strip()
        
        # Strip any markdown that might have leaked through
        output = _clean_markdown(output)
        
        # Expand numbers for speech (temperatures, percentages, etc.)
        output = _expand_numbers_for_speech(output)
        
        return output
        
    except ImportError:
        logger.error("llama-cpp-python not installed")
        return _generate_fallback(items, today_str)
    except Exception as e:
        logger.error(f"Spoken script generation failed: {e}")
        return _generate_fallback(items, today_str)


def _generate_deepseek(
    items: list[Item],
    model_cfg: dict,
    today_str: str = None
) -> str:
    """Generate spoken script using DeepSeek API backend."""
    import os
    import time
    
    try:
        from openai import OpenAI
        
        # Get API key from environment
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            logger.error("DEEPSEEK_API_KEY not found in environment")
            logger.warning("Falling back to deterministic formatting")
            return _generate_fallback(items, today_str)
        
        # Get model from config
        model = model_cfg.get("deepseek_model", "deepseek-chat")
        
        # Initialize DeepSeek client (OpenAI-compatible)
        client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com"
        )
        
        # Build messages for spoken script
        messages = _build_spoken_messages(items, today_str)
        
        # API call with timing
        logger.info(f"Calling DeepSeek API for spoken script with model {model}")
        start_time = time.time()
        
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=1536,
            temperature=0.1  # Very low to reduce hallucination
        )
        
        elapsed = time.time() - start_time
        logger.info(f"DeepSeek API call completed in {elapsed:.2f}s")
        
        output = response.choices[0].message.content.strip()
        
        # Strip any markdown that might have leaked through
        output = _clean_markdown(output)
        
        return output
        
    except ImportError:
        logger.error("openai package not installed")
        logger.warning("Falling back to deterministic formatting")
        return _generate_fallback(items, today_str)
    except Exception as e:
        logger.error(f"DeepSeek API call failed: {e}")
        logger.warning("Falling back to deterministic formatting")
        return _generate_fallback(items, today_str)


def _build_spoken_messages(items: list[Item], today_str: str = None) -> list[dict]:
    """Build chat messages for spoken script generation."""
    
    logger.info(f"Building spoken messages for {len(items)} items")
    for item in items:
        logger.info(f"  Item: [{item.source}] {item.title[:50]}...")
    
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
    
    # SPARSE DAY HANDLING: If only weather (or nothing), return None to trigger deterministic script
    # This prevents hallucination when there's insufficient news content
    non_weather_items = guardian_items + arxiv_items + lab_blog_items + headline_only
    if len(non_weather_items) == 0:
        logger.info("Sparse day detected (only weather or no items) - will use deterministic script")
        return None
    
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
    
    # Debug: save full input to file for inspection
    from pathlib import Path
    Path("briefings").mkdir(parents=True, exist_ok=True)
    Path("briefings/last_spoken_input.txt").write_text(items_text)
    logger.info(f"Spoken script input saved to briefings/last_spoken_input.txt ({len(items_text)} chars)")
    
    system_msg = f"""You are a morning briefing assistant creating a SPOKEN audio script for text-to-speech synthesis.

=== ABSOLUTE GROUNDING RULE ===
You may ONLY mention companies, products, papers, events, technologies, or news items that EXPLICITLY APPEAR in the data below.

Do NOT mention any entity, story, or detail that is not in the provided input.

If the data is sparse, keep the briefing SHORT. NEVER fill space with invented or remembered news.

=== CRITICAL RULES FOR SPOKEN AUDIO ===

1. The first line MUST be EXACTLY this greeting (copy verbatim):
   {greeting_line}

2. NARRATE conversationally like a friend catching Ian up over coffee:
   - DO NOT list items one by one
   - DO NOT say "Title:" or read in list format  
   - DO connect items with natural transitions
   - Group by theme: start with weather, then news/tech, then research
   - Example: "The big story today is Zelenskyy urging the US to keep troops in Europe. Meanwhile, Rome just opened the ruins of a gladiator training school."

3. NEVER include:
   - Vote counts, points, or upvote numbers
   - URLs or web addresses
   - Markdown formatting
   - Meta-commentary like "headline-only item"
   - The words "Title:" "Summary:" "Abstract:"

4. HONESTY CONSTRAINT - ZERO TOLERANCE FOR HALLUCINATION:
   - Only narrate what the provided data explicitly states
   - For items WITH summaries/abstracts: explain what it's about using ONLY that content
   - For items WITHOUT summaries (marked "no summary"): just mention the title naturally and move on - DO NOT invent what it might be about
   - NEVER invent facts, details, companies, technologies, or events not in the data
   - If you don't have information about something, DON'T MENTION IT AT ALL
   - FORBIDDEN examples: "HashiCorp got breached" (not in data), "DeepMind released X" (not in data), "autonomous vehicle testing" (not in data)
   - If a company/product/technology is NOT in the input data below, you MUST NOT mention it

5. For each type:
   - Weather: narrate the conditions
   - Guardian stories: tell what each is about using the provided summary
   - arXiv papers: explain from the abstract in one plain sentence
   - Lab blogs: if summary exists, say what it's about; if "no summary", just mention the title naturally

6. Keep sentences short. Total: 2-3 minutes spoken.

Remember: This runs UNSUPERVISED. Any hallucinated content is a critical failure. Narrate ONLY what the data provides."""
    
    user_msg = f"""Here is today's data to convert into a spoken briefing:

{items_text}

Write the spoken script (starting with the exact greeting line specified):"""
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg}
    ]
    
    return messages


def _generate_sparse_day_script(items: list[Item], today_str: str = None) -> str:
    """Generate script deterministically for sparse days (only weather or nothing).
    
    This prevents hallucination by not asking the model to narrate when there's
    insufficient content. The model might try to 'fill space' with invented news.
    """
    if today_str is None:
        today_str = datetime.now().strftime("%B %d, %Y")
    
    hour = datetime.now().hour
    if hour < 12:
        greeting_time = "morning"
    elif hour < 18:
        greeting_time = "afternoon"
    else:
        greeting_time = "evening"
    
    lines = []
    lines.append(f"Good {greeting_time} Ian, here's your briefing for {today_str}.")
    lines.append("")
    
    # Include weather if present
    weather_items = [it for it in items if it.source == "weather"]
    if weather_items:
        for item in weather_items:
            # Clean up for speech (no degree symbols)
            summary = item.summary.replace("°C", " degrees Celsius").replace("°F", " degrees Fahrenheit")
            summary = summary.replace("°", " degrees")
            lines.append(summary)
        lines.append("")
    
    # Sparse day closer
    lines.append("It's a quiet morning - not much in the news today.")
    lines.append("Have a great day.")
    
    logger.info("Generated deterministic sparse-day script")
    script = " ".join(lines)
    
    # Apply number expansion for consistency (though manual replacement above should handle most)
    script = _expand_numbers_for_speech(script)
    
    return script


def _expand_numbers_for_speech(text: str) -> str:
    """Expand numbers and abbreviations for spoken audio.
    
    Converts numeric forms to spoken equivalents:
    - Temperatures: 4.0°C → "four degrees Celsius"
    - Percentages: 95% → "ninety-five percent"
    - Large numbers: 10,000x → "ten thousand times"
    """
    import re
    
    # Temperature patterns: X°C, X°F, X° (assumed Celsius)
    def temp_replacement(match):
        num_str = match.group(1)
        unit = match.group(2) if match.group(2) else 'C'  # Default to Celsius
        try:
            num = float(num_str)
            # Convert to spoken form
            if num == int(num):
                num_text = str(int(num))
            else:
                num_text = num_str
            
            if num < 0:
                spoken = f"minus {abs(num)}"
            else:
                spoken = num_text
            
            unit_name = "degrees Celsius" if unit == 'C' else "degrees Fahrenheit" if unit == 'F' else "degrees"
            return f"{spoken} {unit_name}"
        except ValueError:
            return match.group(0)  # Return unchanged if not a valid number
    
    # Match: number + °C, °F, or bare °
    text = re.sub(r'([+-]?\d+\.?\d*)°([CF]?)', temp_replacement, text)
    
    # Percentages: X% → "X percent"
    text = re.sub(r'(\d+)%', r'\1 percent', text)
    
    # Large numbers with multipliers: 10,000x → "ten thousand times"
    # Handle comma-separated numbers: 10,000x
    text = re.sub(r'([\d,]+)x', lambda m: f"{m.group(1).replace(',', '')} times", text)
    
    # Simple cases: 10K, 100K, 1M
    multiplier_map = {'K': 'thousand', 'k': 'thousand', 'M': 'million', 'm': 'million'}
    text = re.sub(r'(\d+)([KkMm])x', lambda m: f"{m.group(1)} {multiplier_map[m.group(2)]} times", text)
    text = re.sub(r'(\d+)([KkMm])\+', lambda m: f"{m.group(1)} {multiplier_map[m.group(2)]} plus", text)
    
    return text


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
    
    script = " ".join(lines)
    
    # Apply number expansion for consistency
    script = _expand_numbers_for_speech(script)
    
    return script
