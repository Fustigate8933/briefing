"""LINE Audio deliverer: upload TTS audio to GitHub and push audio message to LINE."""
import base64
import logging
import os
from pathlib import Path

import httpx

from deliver import register_deliverer

logger = logging.getLogger(__name__)


class LINEAudioDeliverer:
    """Upload TTS audio to GitHub and deliver as LINE audio message."""
    name = "line_audio"
    
    def deliver(self, briefing_md: str, date: str, cfg: dict) -> None:
        """Upload audio to GitHub and push to LINE. Returns None (logs errors, never raises)."""
        try:
            # 1. Check if TTS audio exists
            tts_cfg = cfg.get("tts", {})
            audio_dir = Path(tts_cfg.get("output_dir", "briefings/audio"))
            audio_format = tts_cfg.get("format", "wav")
            audio_file = audio_dir / f"{date}.{audio_format}"
            
            if not audio_file.exists():
                logger.warning(f"TTS audio file not found: {audio_file}")
                logger.warning("line_audio deliverer requires TTS to run first")
                return None
            
            # 2. Load credentials
            github_token = os.environ.get("GITHUB_PAT")
            line_token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
            line_user_id = os.environ.get("LINE_USER_ID")
            
            if not github_token:
                logger.warning("GITHUB_PAT not set, cannot upload audio")
                return None
            
            if not line_token or not line_user_id:
                logger.warning("LINE credentials not set (LINE_CHANNEL_ACCESS_TOKEN, LINE_USER_ID)")
                return None
            
            # 3. Upload to GitHub
            logger.info(f"Uploading audio to GitHub: {audio_file.name}")
            audio_url = _upload_to_github(audio_file, date, github_token)
            
            if not audio_url:
                logger.error("Failed to upload audio to GitHub")
                return None
            
            logger.info(f"Audio uploaded to: {audio_url}")
            
            # 4. Calculate audio duration (in milliseconds)
            duration_ms = _get_audio_duration_ms(audio_file)
            
            # 5. Push audio message to LINE
            logger.info("Pushing audio message to LINE")
            success = _push_line_audio(audio_url, duration_ms, line_token, line_user_id)
            
            if success:
                logger.info("LINE audio delivery successful")
            else:
                logger.error("LINE audio delivery failed")
            
            return None
            
        except Exception as e:
            logger.error(f"LINE audio delivery failed: {e}")
            return None


def _upload_to_github(audio_file: Path, date: str, token: str) -> str | None:
    """Upload audio file to GitHub repo and return public URL."""
    try:
        # Read audio file
        with open(audio_file, "rb") as f:
            audio_bytes = f.read()
        
        # Base64 encode for GitHub API
        content_b64 = base64.b64encode(audio_bytes).decode("utf-8")
        
        # GitHub API endpoint
        repo_owner = "Fustigate8933"
        repo_name = "briefing"
        file_path = f"audio/{date}.{audio_file.suffix.lstrip('.')}"
        url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/contents/{file_path}"
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        
        # Check if file already exists (need SHA to update)
        with httpx.Client(timeout=30.0) as client:
            check_resp = client.get(url, headers=headers)
            
            payload = {
                "message": f"Add briefing audio for {date}",
                "content": content_b64,
                "branch": "main"
            }
            
            # If file exists, include SHA to update it
            if check_resp.status_code == 200:
                existing_data = check_resp.json()
                payload["sha"] = existing_data["sha"]
                logger.info(f"Updating existing file (SHA: {existing_data['sha'][:7]}...)")
            
            # Upload/update file
            resp = client.put(url, json=payload, headers=headers)
            
            if resp.status_code in (200, 201):
                # Construct raw.githubusercontent.com URL
                raw_url = f"https://raw.githubusercontent.com/{repo_owner}/{repo_name}/main/{file_path}"
                return raw_url
            else:
                logger.error(f"GitHub API error: {resp.status_code} {resp.text}")
                return None
                
    except Exception as e:
        logger.error(f"GitHub upload failed: {e}")
        return None


def _get_audio_duration_ms(audio_file: Path) -> int:
    """Get audio duration in milliseconds."""
    try:
        import soundfile as sf
        
        with sf.SoundFile(audio_file) as f:
            duration_seconds = len(f) / f.samplerate
            return int(duration_seconds * 1000)
    except Exception as e:
        logger.warning(f"Could not determine audio duration: {e}")
        # Default to 60 seconds if we can't determine duration
        return 60000


def _push_line_audio(audio_url: str, duration_ms: int, token: str, user_id: str) -> bool:
    """Push audio message to LINE."""
    try:
        url = "https://api.line.me/v2/bot/message/push"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "to": user_id,
            "messages": [
                {
                    "type": "audio",
                    "originalContentUrl": audio_url,
                    "duration": duration_ms
                }
            ]
        }
        
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json=payload, headers=headers)
            
            if resp.status_code == 200:
                return True
            else:
                logger.error(f"LINE API error: {resp.status_code} {resp.text}")
                return False
                
    except Exception as e:
        logger.error(f"LINE audio push failed: {e}")
        return False


# Register the deliverer
line_audio = LINEAudioDeliverer()
register_deliverer(line_audio)
