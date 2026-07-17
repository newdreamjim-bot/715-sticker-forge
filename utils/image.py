"""Image processing helpers for WeChat-compatible stickers."""

from __future__ import annotations

import io
import math
import textwrap
import warnings
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def load_image(path: str | Path) -> Image.Image:
    """Open an image and normalize orientation/alpha."""
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        return image.convert("RGBA")


def open_image_bytes(data: bytes) -> Image.Image:
    with Image.open(io.BytesIO(data)) as image:
        image = ImageOps.exif_transpose(image)
        return image.convert("RGBA")


def image_to_png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def remove_background(image: Image.Image) -> Image.Image:
    """Remove background with rembg when available; otherwise return the input."""
    try:
        from rembg import remove
    except ImportError:
        warnings.warn(
            "rembg is not installed; background removal was skipped.",
            RuntimeWarning,
            stacklevel=2,
        )
        return image.convert("RGBA")

    try:
        output = remove(image_to_png_bytes(image))
    except Exception as exc:
        warnings.warn(
            f"rembg failed; background removal was skipped: {exc}",
            RuntimeWarning,
            stacklevel=2,
        )
        return image.convert("RGBA")

    if isinstance(output, bytes):
        return open_image_bytes(output)
    if isinstance(output, Image.Image):
        return output.convert("RGBA")
    raise TypeError(f"Unsupported rembg output type: {type(output)!r}")


def fit_to_canvas(
    image: Image.Image,
    size: tuple[int, int] = (240, 240),
    padding: int = 8,
) -> Image.Image:
    """Fit an RGBA image into a transparent square canvas."""
    image = image.convert("RGBA")
    bbox = image.getbbox()
    if bbox:
        image = image.crop(bbox)

    max_width = max(1, size[0] - padding * 2)
    max_height = max(1, size[1] - padding * 2)
    image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    left = (size[0] - image.width) // 2
    top = (size[1] - image.height) // 2
    canvas.alpha_composite(image, (left, top))
    return canvas


def add_caption(
    image: Image.Image,
    text: str,
    *,
    area_ratio: float = 0.28,
    max_chars: int = 12,
) -> Image.Image:
    """Overlay a compact meme-style caption near the bottom."""
    text = normalize_caption(text, max_chars=max_chars)
    if not text:
        return image.convert("RGBA")

    canvas = image.convert("RGBA").copy()
    draw = ImageDraw.Draw(canvas)
    width, height = canvas.size
    caption_height = max(1, int(height * area_ratio))
    max_text_width = int(width * 0.9)
    wrapped = wrap_caption(text)

    font = choose_font(wrapped, max_text_width, caption_height)
    font_size = getattr(font, "size", 14)
    line_spacing = max(1, font_size // 8)
    line_metrics = [draw.textbbox((0, 0), line, font=font, stroke_width=2) for line in wrapped]
    line_heights = [box[3] - box[1] for box in line_metrics]
    total_height = sum(line_heights) + line_spacing * (len(wrapped) - 1)
    y = height - caption_height + max(0, (caption_height - total_height) // 2)

    for line, box, line_height in zip(wrapped, line_metrics, line_heights):
        line_width = box[2] - box[0]
        x = (width - line_width) // 2
        draw.text(
            (x, y),
            line,
            font=font,
            fill=(255, 255, 255, 255),
            stroke_width=max(2, font_size // 10),
            stroke_fill=(0, 0, 0, 230),
        )
        y += line_height + line_spacing

    return canvas


def create_thumbnail(image: Image.Image, size: tuple[int, int] = (120, 120)) -> Image.Image:
    return fit_to_canvas(image, size=size, padding=4)


def normalize_caption(text: str, max_chars: int = 12) -> str:
    text = " ".join(text.strip().split())
    if len(text) <= max_chars:
        return text
    return text[:max_chars]


def wrap_caption(text: str) -> list[str]:
    if len(text) <= 6:
        return [text]
    if " " in text:
        wrapped = textwrap.wrap(text, width=10, max_lines=2)
        return wrapped or [text]
    midpoint = math.ceil(len(text) / 2)
    return [text[:midpoint], text[midpoint:]]


def choose_font(lines: list[str], max_width: int, max_height: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_path = find_font_path()
    for size in range(42, 12, -2):
        font = ImageFont.truetype(font_path, size=size) if font_path else ImageFont.load_default(size=size)
        boxes = [font.getbbox(line, stroke_width=2) for line in lines]
        widths = [box[2] - box[0] for box in boxes]
        heights = [box[3] - box[1] for box in boxes]
        if max(widths, default=0) <= max_width and sum(heights) <= max_height:
            return font
    return ImageFont.truetype(font_path, size=14) if font_path else ImageFont.load_default(size=14)


def find_font_path() -> str | None:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "C:/Windows/Fonts/msyh.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


def create_placeholder_image(text: str, size: tuple[int, int] = (768, 768)) -> Image.Image:
    """Create a deterministic local placeholder when no generator is available."""
    base = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)
    color = color_from_text(text)

    margin = int(size[0] * 0.14)
    body_box = (margin, margin, size[0] - margin, size[1] - margin)
    shadow_offset = int(size[0] * 0.025)
    draw.rounded_rectangle(
        (
            body_box[0] + shadow_offset,
            body_box[1] + shadow_offset,
            body_box[2] + shadow_offset,
            body_box[3] + shadow_offset,
        ),
        radius=int(size[0] * 0.18),
        fill=(0, 0, 0, 55),
    )
    draw.rounded_rectangle(
        body_box,
        radius=int(size[0] * 0.18),
        fill=color + (255,),
        outline=(255, 255, 255, 255),
        width=max(4, size[0] // 50),
    )

    eye_y = int(size[1] * 0.39)
    eye_r = int(size[0] * 0.04)
    for eye_x in (int(size[0] * 0.41), int(size[0] * 0.59)):
        draw.ellipse(
            (eye_x - eye_r, eye_y - eye_r, eye_x + eye_r, eye_y + eye_r),
            fill=(24, 24, 24, 255),
        )

    mouth_box = (
        int(size[0] * 0.39),
        int(size[1] * 0.48),
        int(size[0] * 0.61),
        int(size[1] * 0.63),
    )
    draw.arc(mouth_box, start=10, end=170, fill=(24, 24, 24, 255), width=max(5, size[0] // 45))

    return base


def color_from_text(text: str) -> tuple[int, int, int]:
    digest = sum(ord(char) for char in text)
    palette = [
        (245, 111, 101),
        (247, 178, 74),
        (95, 187, 123),
        (73, 169, 230),
        (164, 125, 241),
        (238, 112, 169),
    ]
    return palette[digest % len(palette)]
