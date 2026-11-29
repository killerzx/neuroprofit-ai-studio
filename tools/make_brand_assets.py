#!/usr/bin/env python3
"""Render brand assets for the NeuroProfit AI Studio public site.

Deterministic, offline: no randomness, no external files, no network.
Produces an opaque 1024x1024 PNG app icon (the size TikTok's app profile asks
for), smaller icons, a favicon and an Open Graph card.

Usage: .venv/bin/python site/tools/make_brand_assets.py
"""

from __future__ import annotations

import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "assets")

SIZE = 1024
SS = 2  # supersampling factor for the master icon

NAVY_TOP = (7, 12, 26)
NAVY_BOTTOM = (14, 22, 44)
INDIGO = (94, 126, 255)
VIOLET = (168, 85, 247)
MINT = (52, 229, 192)


def gradient(size: int, c1, c2, vertical: bool = True) -> Image.Image:
    t = np.linspace(0.0, 1.0, size, dtype=np.float32)
    field = np.repeat(t[:, None], size, axis=1) if vertical else (t[:, None] + t[None, :]) / 2.0
    arr = np.empty((size, size, 3), dtype=np.uint8)
    for i in range(3):
        arr[..., i] = np.rint(c1[i] + (c2[i] - c1[i]) * field).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def glow_layer(size: int, cx: float, cy: float, radius: float, color, strength: float) -> Image.Image:
    """Small radial glow, upscaled by the caller."""
    small = 384
    t = np.linspace(-1.0, 1.0, small, dtype=np.float32)
    xx, yy = np.meshgrid(t, t)
    r = np.sqrt(((xx - (cx / size * 2 - 1)) ** 2) + ((yy - (cy / size * 2 - 1)) ** 2))
    falloff = np.clip(1.0 - r / (radius / size * 2), 0.0, 1.0) ** 2.2 * strength
    arr = np.empty((small, small, 3), dtype=np.uint8)
    for i in range(3):
        arr[..., i] = np.clip(color[i] * falloff, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB").resize((size, size), Image.BICUBIC)


def build_icon(size: int = SIZE) -> Image.Image:
    n = size * SS

    base = gradient(n, NAVY_TOP, NAVY_BOTTOM, vertical=True)
    base = ImageChops.add(base, glow_layer(n, n * 0.22, n * 0.14, n * 0.95, (62, 84, 240), 0.60))
    base = ImageChops.add(base, glow_layer(n, n * 0.84, n * 0.88, n * 0.85, (138, 62, 226), 0.42))

    # Monogram "N": polyline with round caps, filled with an indigo→violet gradient.
    mask = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(mask)
    stroke = int(n * 0.132)
    x_left, x_right = n * 0.320, n * 0.680
    y_top, y_bottom = n * 0.268, n * 0.732
    pts = [(x_left, y_bottom), (x_left, y_top), (x_right, y_bottom), (x_right, y_top)]
    d.line(pts, fill=255, width=stroke, joint="curve")
    r = stroke / 2
    for px_, py_ in pts:
        d.ellipse([px_ - r, py_ - r, px_ + r, py_ + r], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(n * 0.0012))

    glyph = gradient(n, INDIGO, VIOLET, vertical=False)
    base.paste(glyph, (0, 0), mask)

    # Mint accent dot above the right stem: the "signal".
    dot = Image.new("L", (n, n), 0)
    dr = n * 0.033
    dcx, dcy = x_right, y_top - n * 0.115
    ImageDraw.Draw(dot).ellipse([dcx - dr, dcy - dr, dcx + dr, dcy + dr], fill=255)
    dot = dot.filter(ImageFilter.GaussianBlur(n * 0.0008))
    base.paste(Image.new("RGB", (n, n), MINT), (0, 0), dot)

    return base.resize((size, size), Image.LANCZOS)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    master = build_icon(SIZE)

    outputs = {
        "logo-1024.png": master,
        "icon-512.png": master.resize((512, 512), Image.LANCZOS),
        "icon-192.png": master.resize((192, 192), Image.LANCZOS),
        "apple-touch-icon.png": master.resize((180, 180), Image.LANCZOS),
        "favicon.png": master.resize((64, 64), Image.LANCZOS),
    }
    for name, img in outputs.items():
        img.save(os.path.join(OUT, name), "PNG", optimize=True)

    # Open Graph card 1200x630: icon on the brand gradient, no text (no font dependency).
    card = gradient(630, NAVY_TOP, NAVY_BOTTOM, vertical=True).resize((1200, 630), Image.BICUBIC)
    card.paste(master.resize((420, 420), Image.LANCZOS), (390, 105))
    card.save(os.path.join(OUT, "og-image.png"), "PNG", optimize=True)

    for name in sorted(outputs) + ["og-image.png"]:
        path = os.path.join(OUT, name)
        with Image.open(path) as im:
            print(f"{name}: {im.size[0]}x{im.size[1]} {im.mode} {os.path.getsize(path) / 1024:.1f} KiB")


if __name__ == "__main__":
    main()
