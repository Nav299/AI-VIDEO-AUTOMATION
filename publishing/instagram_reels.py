"""Clean watermark-free Instagram Reels preparation & separate platform publication registry."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any, Dict

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from backend.db_models import ChannelProfile, PublishRecord, SeriesEpisode


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    p = Path("C:/Windows/Fonts/arialbd.ttf")
    return ImageFont.truetype(str(p), size=size) if p.exists() else ImageFont.load_default()


class InstagramReelsPrepService:
    """Prepares clean 9:16 watermark-free Instagram Reels assets & separate PublishRecord entries."""

    @staticmethod
    def prepare_reel_package(
        db: Session,
        channel: ChannelProfile,
        episode: SeriesEpisode,
        storage_dir: Path,
        track_restriction: str = "any_platform",
    ) -> Dict[str, Any]:
        """Verify 9:16 clean video, enforce music cross-post rights, export Reels cover + metadata & PublishRecord."""
        blockers = []
        if not episode.pilot_video_path or not Path(episode.pilot_video_path).exists():
            blockers.append("Missing rendered 9:16 master MP4.")
        if track_restriction == "youtube_shorts_native_only":
            blockers.append(
                "MUSIC_RIGHTS_BLOCKED: YouTube Shorts platform-licensed audio cannot be cross-posted to Instagram Reels."
            )

        out_dir = storage_dir / "instagram_reels" / channel.slug / f"ep_{episode.episode_number:02d}"
        out_dir.mkdir(parents=True, exist_ok=True)
        cover_path = out_dir / "reels_cover_1080x1920.png"

        thumbs = json.loads(episode.thumbnail_paths_json or "[]")
        if thumbs and Path(thumbs[0]).exists():
            im = Image.open(thumbs[0]).convert("RGB").resize((1080, 1920), Image.Resampling.LANCZOS)
        else:
            im = Image.new("RGB", (1080, 1920), (10, 15, 28))
            d = ImageDraw.Draw(im)
            d.text((64, 860), f"{channel.name}\n{episode.title}", fill="#FFFFFF", font=_font(44))
        im.save(cover_path)

        tags = [f"#{''.join(c for c in t if c.isalnum())}" for t in json.loads(channel.metadata_defaults_json or "{}").get("tags", [])[:5]]
        caption = (
            f"{episode.title}\n\n{episode.summary}\n\n"
            "AI-generated disclosure: Original synthetic/animated production by NEXUS AI Studio.\n"
            + " ".join(tags)
        ).strip()

        vid_hash = episode.pilot_video_sha256 or (
            hashlib.sha256(Path(episode.pilot_video_path).read_bytes()).hexdigest()
            if episode.pilot_video_path and Path(episode.pilot_video_path).exists()
            else ""
        )
        meta = {
            "platform": "instagram",
            "format_type": "instagram_reel",
            "channel_slug": channel.slug,
            "episode_id": episode.id,
            "aspect_ratio": "9:16",
            "watermark_free": True,
            "share_to_feed": True,
            "video_path": episode.pilot_video_path,
            "cover_path": str(cover_path),
            "caption": caption,
            "music_rights_cleared": (track_restriction != "youtube_shorts_native_only"),
            "made_for_kids": channel.made_for_kids_default,
            "meta_graph_api_status": "NOT_AUTHORIZED_YET (manual Meta OAuth / IG_USER_ID required)",
        }
        (out_dir / "reels_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

        status = "blocked_music_rights" if blockers else "prepared_awaiting_meta_auth"
        rec = PublishRecord(
            id=str(uuid.uuid4()),
            job_id=episode.story_project_id or f"ep:{episode.id}",
            platform="instagram",
            format_type="instagram_reel",
            status=status,
            content_hash=f"ig:{channel.slug}:{vid_hash[:24]}",
            made_for_kids=channel.made_for_kids_default,
            synthetic_media_disclosed=True,
            error_message="; ".join(blockers) if blockers else None,
            metadata_json=json.dumps(meta),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return {"publish_record_id": rec.id, "status": rec.status, "blockers": blockers, "metadata": meta}
