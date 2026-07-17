"""Sticker output helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image


@dataclass(frozen=True)
class StickerResult:
    text: str
    sticker_path: Path
    thumbnail_path: Path


def slugify_text(text: str, fallback: str = "sticker") -> str:
    slug = re.sub(r"\s+", "-", text.strip().lower())
    slug = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff_-]+", "", slug)
    return slug[:36].strip("-_") or fallback


def output_paths(output_dir: str | Path, text: str) -> tuple[Path, Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = slugify_text(text)
    base = output_dir / f"{timestamp}-{slug}"
    for index in range(1000):
        suffix = "" if index == 0 else f"-{index:03d}"
        sticker_path = output_dir / f"{base.name}{suffix}.png"
        thumbnail_path = output_dir / f"{base.name}{suffix}-thumb.png"
        if not sticker_path.exists() and not thumbnail_path.exists():
            return sticker_path, thumbnail_path
    raise FileExistsError(f"Could not create a unique output filename in {output_dir}")


def save_sticker_pair(
    image: Image.Image,
    thumbnail: Image.Image,
    *,
    text: str,
    output_dir: str | Path,
) -> StickerResult:
    sticker_path, thumbnail_path = output_paths(output_dir, text)
    image.save(sticker_path, format="PNG", optimize=True)
    thumbnail.save(thumbnail_path, format="PNG", optimize=True)
    return StickerResult(text=text, sticker_path=sticker_path, thumbnail_path=thumbnail_path)
