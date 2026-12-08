"""LINE deliverer: push messages via LINE Messaging API."""
import logging
import os
import re

import httpx

from deliver import register_deliverer


logger = logging.getLogger(__name__)


class LINEDeliverer:
    """Deliver briefing to LINE via Messaging API."""
    name = "line"
    
    def deliver(self, briefing_md: str, date: str, cfg: dict) -> None:
        """Push briefing to LINE. Returns None (logs errors, never raises)."""
        try:
            # Load credentials from environment
            token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
            user_id = os.environ.get("LINE_USER_ID")
            
            if not token or not user_id:
                logger.warning("LINE credentials not set (LINE_CHANNEL_ACCESS_TOKEN, LINE_USER_ID)")
                return None
            
            # Convert markdown to plain text suitable for LINE
            plain_text = _markdown_to_plain_text(briefing_md, date)
            
            # Split into chunks (<=5000 chars each)
            chunks = _chunk_text(plain_text, max_chars=5000)
            
            # LINE allows max 5 messages per push
            if len(chunks) > 5:
                logger.warning(f"Briefing too long ({len(chunks)} chunks), truncating to 5 messages")
                chunks = chunks[:4]
                chunks.append("...(briefing truncated due to LINE message limit)")
            
            # Build message objects
            messages = [{"type": "text", "text": chunk} for chunk in chunks]
            
            # Push to LINE API
            url = "https://api.line.me/v2/bot/message/push"
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            payload = {
                "to": user_id,
                "messages": messages
            }
            
            # Synchronous HTTP request (LINE deliverer is sync)
            import httpx
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                
                if resp.status_code == 200:
                    logger.info(f"LINE delivery successful ({len(chunks)} message(s))")
                else:
                    logger.error(f"LINE API error: {resp.status_code} {resp.text}")
                
            return None
            
        except Exception as e:
            logger.error(f"LINE delivery failed: {e}")
            return None


def _markdown_to_plain_text(md: str, date: str) -> str:
    """Convert markdown to plain text suitable for LINE."""
    # Add date header
    text = f"📰 BRIEFING — {date}\n\n"
    
    # Strip markdown formatting but keep structure
    lines = md.split("\n")
    for line in lines:
        # Headers: convert ## Header -> Header
        if line.startswith("##"):
            text += "\n" + line.lstrip("#").strip() + "\n"
        # Bullet points: keep as-is or convert
        elif line.strip().startswith("- "):
            text += line + "\n"
        # Links: convert [text](url) -> text (url)
        elif "[" in line and "](" in line:
            line = re.sub(r'\[([^\]]+)\]\(([^\)]+)\)', r'\1 (\2)', line)
            text += line + "\n"
        else:
            text += line + "\n"
    
    return text.strip()


def _chunk_text(text: str, max_chars: int = 5000) -> list[str]:
    """Split text into chunks at line boundaries."""
    if len(text) <= max_chars:
        return [text]
    
    chunks = []
    lines = text.split("\n")
    current_chunk = ""
    
    for line in lines:
        # If adding this line would exceed limit, save current chunk
        if len(current_chunk) + len(line) + 1 > max_chars:
            if current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = line + "\n"
            else:
                # Single line exceeds limit, force split
                chunks.append(line[:max_chars])
                current_chunk = line[max_chars:] + "\n"
        else:
            current_chunk += line + "\n"
    
    # Add remaining chunk
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    return chunks


# Register the deliverer
line = LINEDeliverer()
register_deliverer(line)
