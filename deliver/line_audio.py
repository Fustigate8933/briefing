"""LINE audio deliverer: upload audio to GitHub releases and push to LINE."""
import json
import logging
import os
import subprocess
from pathlib import Path

import httpx

from deliver import register_deliverer

logger = logging.getLogger(__name__)


class LINEAudioDeliverer:
    """Deliver briefing audio to LINE via GitHub release hosting."""
    name = "line_audio"
    
    def deliver(self, briefing_md: str, date: str, cfg: dict) -> None:
        """Upload audio to GitHub release and push to LINE. Returns None (never raises)."""
        try:
            # Check if TTS generated audio
            m4a_path = cfg.get("_audio_m4a_path")
            if not m4a_path or not Path(m4a_path).exists():
                logger.warning("No m4a audio file found, skipping LINE audio delivery")
                return None
            
            # Load credentials
            github_token = os.environ.get("GITHUB_PAT")
            line_token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
            line_user_id = os.environ.get("LINE_USER_ID")
            
            if not github_token:
                logger.warning("GITHUB_PAT not set, skipping audio hosting")
                return None
            if not line_token or not line_user_id:
                logger.warning("LINE credentials not set, skipping audio push")
                return None
            
            # Get audio host config
            audio_cfg = cfg.get("audio_host", {})
            repo = audio_cfg.get("repo", "Fustigate8933/briefing")
            release_tag = audio_cfg.get("release_tag", "daily-audio")
            
            # Get audio duration in milliseconds
            duration_ms = _get_audio_duration_ms(m4a_path)
            if duration_ms is None:
                logger.error("Failed to determine audio duration")
                return None
            
            # Upload to GitHub release
            audio_url = _upload_to_github_release(
                repo, release_tag, m4a_path, date, github_token
            )
            if not audio_url:
                logger.error("Failed to upload audio to GitHub release")
                return None
            
            logger.info(f"Audio uploaded to: {audio_url}")
            
            # Push audio message to LINE
            _push_line_audio(audio_url, duration_ms, line_token, line_user_id)
            
            return None
            
        except Exception as e:
            logger.error(f"LINE audio delivery failed: {e}")
            return None


def _get_audio_duration_ms(audio_path: str) -> int | None:
    """Get audio duration in milliseconds using ffprobe."""
    try:
        result = subprocess.run([
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            audio_path
        ], capture_output=True, text=True, check=True)
        
        duration_seconds = float(result.stdout.strip())
        duration_ms = int(duration_seconds * 1000)
        logger.info(f"Audio duration: {duration_ms}ms ({duration_seconds:.1f}s)")
        return duration_ms
        
    except Exception as e:
        logger.error(f"Failed to get audio duration: {e}")
        return None


def _upload_to_github_release(
    repo: str, tag: str, audio_path: str, date: str, token: str
) -> str | None:
    """Upload audio to GitHub release, managing release lifecycle.
    
    Returns the public browser_download_url of the uploaded asset.
    """
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        
        with httpx.Client(timeout=30.0) as client:
            # 1. Get or create the release
            release_url = f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
            resp = client.get(release_url, headers=headers)
            
            if resp.status_code == 404:
                # Create new release
                logger.info(f"Creating release {tag}")
                create_url = f"https://api.github.com/repos/{repo}/releases"
                create_payload = {
                    "tag_name": tag,
                    "name": "Daily Audio Briefing",
                    "body": "Automated daily briefing audio. Only the most recent file is kept.",
                    "draft": False,
                    "prerelease": False
                }
                resp = client.post(create_url, headers=headers, json=create_payload)
                if resp.status_code != 201:
                    logger.error(f"Failed to create release: {resp.status_code} {resp.text}")
                    return None
                release_data = resp.json()
            elif resp.status_code == 200:
                release_data = resp.json()
            else:
                logger.error(f"Failed to get release: {resp.status_code} {resp.text}")
                return None
            
            release_id = release_data["id"]
            upload_url = release_data["upload_url"].split("{")[0]  # Strip template
            
            # 2. Delete existing assets
            existing_assets = release_data.get("assets", [])
            for asset in existing_assets:
                asset_id = asset["id"]
                asset_name = asset["name"]
                logger.info(f"Deleting old asset: {asset_name}")
                delete_url = f"https://api.github.com/repos/{repo}/releases/assets/{asset_id}"
                resp = client.delete(delete_url, headers=headers)
                if resp.status_code not in (204, 200):
                    logger.warning(f"Failed to delete asset {asset_id}: {resp.status_code}")
            
            # 3. Upload new asset
            asset_name = f"briefing-{date}.m4a"
            logger.info(f"Uploading {asset_name} to release")
            
            with open(audio_path, "rb") as f:
                audio_data = f.read()
            
            upload_headers = headers.copy()
            upload_headers["Content-Type"] = "audio/mp4"
            
            upload_resp = client.post(
                f"{upload_url}?name={asset_name}",
                headers=upload_headers,
                content=audio_data
            )
            
            if upload_resp.status_code != 201:
                logger.error(f"Failed to upload asset: {upload_resp.status_code} {upload_resp.text}")
                return None
            
            asset_data = upload_resp.json()
            download_url = asset_data["browser_download_url"]
            
            logger.info(f"Asset uploaded successfully: {download_url}")
            return download_url
            
    except Exception as e:
        logger.error(f"GitHub release upload failed: {e}")
        return None


def _push_line_audio(audio_url: str, duration_ms: int, token: str, user_id: str) -> None:
    """Push audio message to LINE."""
    try:
        url = "https://api.line.me/v2/bot/message/push"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        payload = {
            "to": user_id,
            "messages": [{
                "type": "audio",
                "originalContentUrl": audio_url,
                "duration": duration_ms
            }]
        }
        
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json=payload, headers=headers)
            
            if resp.status_code == 200:
                logger.info(f"LINE audio push successful (HTTP {resp.status_code})")
            else:
                logger.error(f"LINE audio push failed: {resp.status_code} {resp.text}")
                
    except Exception as e:
        logger.error(f"LINE audio push failed: {e}")


# Register the deliverer
line_audio = LINEAudioDeliverer()
register_deliverer(line_audio)
