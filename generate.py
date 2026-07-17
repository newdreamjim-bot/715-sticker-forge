#!/usr/bin/env python3
"""Generate WeChat-ready 240x240 PNG stickers."""

from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path
from typing import Any

import requests
from PIL import Image

import config
from utils.image import (
    add_caption,
    create_placeholder_image,
    create_thumbnail,
    fit_to_canvas,
    image_to_png_bytes,
    load_image,
    open_image_bytes,
    remove_background,
)
from utils.sticker import StickerResult, save_sticker_pair


class FluxError(RuntimeError):
    """Raised when local image generation cannot produce an image."""


def build_prompt(text: str) -> str:
    return f"{text}, {config.DEFAULT_PROMPT_SUFFIX}"


def generate_source_image(text: str, image_path: str | Path | None = None) -> Image.Image:
    """Generate a source image with local FLUX-compatible APIs or fallback locally."""
    prompt = build_prompt(text)
    if image_path and not Path(image_path).exists():
        raise FileNotFoundError(f"Input image does not exist: {image_path}")

    try:
        if image_path:
            return flux_img2img(prompt, Path(image_path))
        return flux_txt2img(prompt)
    except FluxError as exc:
        print(f"[warn] FLUX unavailable: {exc}", file=sys.stderr)
        if image_path:
            print("[warn] Using the input image as the source.", file=sys.stderr)
            return load_image(image_path)
        print("[warn] Using a local placeholder image for development.", file=sys.stderr)
        return create_placeholder_image(text)


def flux_txt2img(prompt: str) -> Image.Image:
    if config.FLUX_API_URL:
        return call_generic_flux(prompt)

    provider = config.FLUX_PROVIDER
    if provider in {"auto", "sdwebui", "forge"}:
        try:
            return call_sd_webui_txt2img(prompt)
        except FluxError:
            if provider != "auto":
                raise

    raise FluxError(
        "No usable FLUX endpoint found. Set FLUX_API_URL or SD_WEBUI_URL if your service is running."
    )


def flux_img2img(prompt: str, image_path: Path) -> Image.Image:
    if not image_path.exists():
        raise FluxError(f"Input image does not exist: {image_path}")

    if config.FLUX_API_URL:
        return call_generic_flux(prompt, image_path=image_path)

    provider = config.FLUX_PROVIDER
    if provider in {"auto", "sdwebui", "forge"}:
        try:
            return call_sd_webui_img2img(prompt, image_path)
        except FluxError:
            if provider != "auto":
                raise

    raise FluxError(
        "No usable FLUX img2img endpoint found. Set FLUX_API_URL or SD_WEBUI_URL if your service is running."
    )


def call_sd_webui_txt2img(prompt: str) -> Image.Image:
    url = f"{config.SD_WEBUI_URL}/sdapi/v1/txt2img"
    payload = {
        "prompt": prompt,
        "negative_prompt": config.DEFAULT_NEGATIVE_PROMPT,
        "width": config.IMAGE_WIDTH,
        "height": config.IMAGE_HEIGHT,
        "steps": config.INFERENCE_STEPS,
        "cfg_scale": config.GUIDANCE_SCALE,
        "sampler_name": "Euler",
        "batch_size": 1,
        "n_iter": 1,
    }
    response = post_json(url, payload)
    return image_from_sd_response(response)


def call_sd_webui_img2img(prompt: str, image_path: Path) -> Image.Image:
    url = f"{config.SD_WEBUI_URL}/sdapi/v1/img2img"
    source = load_image(image_path)
    payload = {
        "prompt": prompt,
        "negative_prompt": config.DEFAULT_NEGATIVE_PROMPT,
        "init_images": [base64.b64encode(image_to_png_bytes(source)).decode("ascii")],
        "width": config.IMAGE_WIDTH,
        "height": config.IMAGE_HEIGHT,
        "steps": config.INFERENCE_STEPS,
        "cfg_scale": config.GUIDANCE_SCALE,
        "denoising_strength": config.IMG2IMG_DENOISING_STRENGTH,
        "sampler_name": "Euler",
        "batch_size": 1,
        "n_iter": 1,
    }
    response = post_json(url, payload)
    return image_from_sd_response(response)


def call_generic_flux(prompt: str, image_path: Path | None = None) -> Image.Image:
    payload: dict[str, Any] = {
        "prompt": prompt,
        "width": config.IMAGE_WIDTH,
        "height": config.IMAGE_HEIGHT,
        "steps": config.INFERENCE_STEPS,
        "guidance_scale": config.GUIDANCE_SCALE,
    }
    if image_path:
        source = load_image(image_path)
        payload["image"] = base64.b64encode(image_to_png_bytes(source)).decode("ascii")

    response = post_json(config.FLUX_API_URL, payload)
    return image_from_generic_response(response)


def post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        response = requests.post(url, json=payload, timeout=config.FLUX_TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise FluxError(str(exc)) from exc

    try:
        data = response.json()
    except json.JSONDecodeError as exc:
        raise FluxError(f"{url} did not return JSON") from exc
    if not isinstance(data, dict):
        raise FluxError(f"{url} returned an unsupported JSON payload")
    return data


def image_from_sd_response(data: dict[str, Any]) -> Image.Image:
    images = data.get("images")
    if not isinstance(images, list) or not images:
        raise FluxError("SD WebUI response did not include images")
    return image_from_base64(str(images[0]))


def image_from_generic_response(data: dict[str, Any]) -> Image.Image:
    for key in ("image", "image_base64", "b64_json", "output", "result"):
        value = data.get(key)
        if isinstance(value, str):
            if looks_like_image_path(value):
                return load_image(Path(value).expanduser())
            return image_from_base64(value)
        if isinstance(value, list) and value:
            first = value[0]
            if isinstance(first, str):
                return image_from_base64(first)
            if isinstance(first, dict):
                return image_from_generic_response(first)
    raise FluxError("Generic FLUX response did not include a supported image field")


def looks_like_image_path(value: str) -> bool:
    if len(value) > 512:
        return False
    path = Path(value).expanduser()
    return path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and path.exists()


def image_from_base64(value: str) -> Image.Image:
    if "," in value and value.split(",", 1)[0].startswith("data:"):
        value = value.split(",", 1)[1]
    try:
        return open_image_bytes(base64.b64decode(value))
    except Exception as exc:
        raise FluxError("Could not decode generated image") from exc


def make_sticker(
    text: str,
    image_path: str | Path | None = None,
    *,
    output_dir: str | Path = config.OUTPUT_DIR,
    caption: bool = config.CAPTION_ENABLED,
) -> StickerResult:
    if not text.strip():
        raise ValueError("text cannot be empty")

    source = generate_source_image(text, image_path=image_path)
    cutout = remove_background(source)
    sticker = fit_to_canvas(cutout, size=config.STICKER_SIZE)
    if caption:
        sticker = add_caption(
            sticker,
            text,
            area_ratio=config.CAPTION_AREA_RATIO,
            max_chars=config.CAPTION_MAX_CHARS,
        )
    thumbnail = create_thumbnail(sticker, size=config.THUMBNAIL_SIZE)
    return save_sticker_pair(sticker, thumbnail, text=text, output_dir=output_dir)


def read_batch_file(path: str | Path) -> list[tuple[str, Path | None]]:
    entries: list[tuple[str, Path | None]] = []
    for line_number, raw_line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "|" in line:
            text, image = [part.strip() for part in line.split("|", 1)]
            entries.append((text, Path(image) if image else None))
        else:
            entries.append((line, None))
        if not entries[-1][0]:
            raise ValueError(f"Empty prompt on line {line_number}")
    return entries


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate 240x240 WeChat sticker PNGs.")
    parser.add_argument("--text", help="Prompt text for one sticker.")
    parser.add_argument("--image", help="Optional source image for img2img/style transfer.")
    parser.add_argument("--batch", help="Batch prompt file. Use one prompt per line or text|image_path.")
    parser.add_argument("--output-dir", default=str(config.OUTPUT_DIR), help="Output directory.")
    parser.add_argument("--no-caption", action="store_true", help="Do not render text on the sticker.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    caption = not args.no_caption

    if args.batch:
        entries = read_batch_file(args.batch)
        if not entries:
            print(f"No prompts found in {args.batch}", file=sys.stderr)
            return 1
        results: list[StickerResult] = []
        had_error = False
        for text, image_path in entries:
            try:
                results.append(
                    make_sticker(text, image_path=image_path, output_dir=args.output_dir, caption=caption)
                )
            except Exception as exc:
                had_error = True
                print(f"error: failed to generate {text!r}: {exc}", file=sys.stderr)
        print_results(results)
        return 1 if had_error else 0

    if not args.text:
        print("--text or --batch is required", file=sys.stderr)
        return 2

    try:
        result = make_sticker(args.text, image_path=args.image, output_dir=args.output_dir, caption=caption)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print_results([result])
    return 0


def print_results(results: list[StickerResult]) -> None:
    for result in results:
        print(f"sticker: {result.sticker_path}")
        print(f"thumb:   {result.thumbnail_path}")


if __name__ == "__main__":
    raise SystemExit(main())
