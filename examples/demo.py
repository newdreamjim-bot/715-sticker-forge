"""Minimal usage example for 715-sticker-forge."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from generate import make_sticker


if __name__ == "__main__":
    result = make_sticker("一只戴墨镜的猫")
    print(result.sticker_path)
    print(result.thumbnail_path)
