"""Generate the 1920x1080 dark charcoal Power BI canvas background.

Produces the same image as before by default: a dark charcoal main area
(RGB 15, 15, 18), a slightly lighter left sidebar (RGB 24, 24, 27) and a
4px Blinkit-green (RGB 12, 131, 70) divider. Output path and canvas size
are configurable so the background can be regenerated for other layouts.

Usage:
    python generate_blinkit_bg.py [--output PATH] [--width N] [--height N]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

SIDEBAR_WIDTH = 300
SIDEBAR_RGB = (24, 24, 27)
MAIN_RGB = (15, 15, 18)
DIVIDER_RGB = (12, 131, 70)  # Blinkit green
DIVIDER_WIDTH = 4


def generate_background(
    output: Path,
    width: int = 1920,
    height: int = 1080,
    sidebar_width: int = SIDEBAR_WIDTH,
) -> Path:
    """Render the canvas and save it as PNG. Returns the output path."""
    if sidebar_width < DIVIDER_WIDTH or sidebar_width >= width:
        raise ValueError(
            f"sidebar_width must be between {DIVIDER_WIDTH} and {width - 1}, "
            f"got {sidebar_width}"
        )
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    arr[:, sidebar_width:] = MAIN_RGB
    arr[:, :sidebar_width] = SIDEBAR_RGB
    arr[:, sidebar_width:sidebar_width + DIVIDER_WIDTH] = DIVIDER_RGB
    img = Image.fromarray(arr)
    img.save(output, "PNG")
    print(f"Background image '{output}' successfully generated in Dark mode!")
    return output


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate the dark-mode Power BI canvas background."
    )
    parser.add_argument(
        "--output", type=Path, default=Path("Blinkit_Background.png"),
        help="Output PNG path (default: Blinkit_Background.png)",
    )
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--sidebar-width", type=int, default=SIDEBAR_WIDTH)
    args = parser.parse_args(argv)
    generate_background(args.output, args.width, args.height, args.sidebar_width)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
