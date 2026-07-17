"""Runtime configuration for 715-sticker-forge."""

from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = Path(os.getenv("STICKER_OUTPUT_DIR", PROJECT_ROOT / "output"))

STICKER_SIZE = (240, 240)
THUMBNAIL_SIZE = (120, 120)

DEFAULT_NEGATIVE_PROMPT = (
    "low quality, blurry, text artifacts, watermark, logo, extra fingers, "
    "bad anatomy, cropped subject"
)
DEFAULT_PROMPT_SUFFIX = (
    "cute expressive sticker, single centered character, transparent-friendly "
    "background, clean bold shape, high contrast, no embedded text"
)

FLUX_API_URL = os.getenv("FLUX_API_URL", "").strip()
FLUX_PROVIDER = os.getenv("FLUX_PROVIDER", "auto").strip().lower()
FLUX_TIMEOUT_SECONDS = float(os.getenv("FLUX_TIMEOUT_SECONDS", "120"))

SD_WEBUI_URL = os.getenv("SD_WEBUI_URL", "http://127.0.0.1:7860").rstrip("/")

IMAGE_WIDTH = int(os.getenv("STICKER_SOURCE_WIDTH", "768"))
IMAGE_HEIGHT = int(os.getenv("STICKER_SOURCE_HEIGHT", "768"))
INFERENCE_STEPS = int(os.getenv("STICKER_STEPS", "24"))
GUIDANCE_SCALE = float(os.getenv("STICKER_GUIDANCE_SCALE", "3.5"))
IMG2IMG_DENOISING_STRENGTH = float(os.getenv("STICKER_IMG2IMG_DENOISE", "0.65"))

CAPTION_ENABLED = os.getenv("STICKER_CAPTION", "1") not in {"0", "false", "False"}
CAPTION_MAX_CHARS = int(os.getenv("STICKER_CAPTION_MAX_CHARS", "12"))
CAPTION_AREA_RATIO = float(os.getenv("STICKER_CAPTION_AREA_RATIO", "0.28"))
