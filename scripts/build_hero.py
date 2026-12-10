"""Generate assets/hero.svg with animated CSS/SMIL typography and floating live app cards."""

from __future__ import annotations

import base64
import io
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
FRAMES_DIR = REPO_ROOT.parent / "frames"

MAX_HERO_BYTES = 300 * 1024

CARD_SPECS = [
    # (filename, label, x, y, rotate_deg, delay_s, anim_cls)
    ("pulse-arena.jpg", "ultrapulsearena.vercel.app", 648, 30, -5.0, 0.0, "float-a"),
    ("dlilek-mlak.jpg", "dlilek-mlak.vercel.app", 815, 150, 3.0, -2.0, "float-b"),
    ("velox.jpg", "Velox Browser", 662, 130, -2.0, -4.0, "float-c"),
]


def encode_jpeg_data_uri(img_path: Path, width: int = 340, height: int = 212, quality: int = 68) -> str:
    with Image.open(img_path) as im:
        rgb = im.convert("RGB")
        resized = rgb.resize((width, height), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="JPEG", quality=quality, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def build_card_svg(
    data_uri: str,
    title: str,
    x: int,
    y: int,
    rotate_deg: float,
    anim_cls: str,
    idx: int,
) -> str:
    card_w = 340
    bar_h = 22
    img_h = 212
    total_h = bar_h + img_h
    clip_id = f"card-clip-{idx}"
    return f"""
    <defs>
      <clipPath id="{clip_id}">
        <rect x="0" y="0" width="{card_w}" height="{total_h}" rx="10" />
      </clipPath>
    </defs>
    <g transform="translate({x}, {y}) rotate({rotate_deg})">
      <g class="{anim_cls}" filter="url(#card-shadow)">
        <g clip-path="url(#{clip_id})">
          <rect x="0" y="0" width="{card_w}" height="{total_h}" fill="#161b22" />
          <rect x="0" y="0" width="{card_w}" height="{bar_h}" fill="#1c2128" />
          <circle cx="13" cy="11" r="3.4" fill="#ff5f57" />
          <circle cx="24" cy="11" r="3.4" fill="#febc2e" />
          <circle cx="35" cy="11" r="3.4" fill="#28c840" />
          <text x="{card_w // 2}" y="14.5" text-anchor="middle" fill="#8b949e" font-family="'Segoe UI', system-ui, sans-serif" font-size="9.5">{title}</text>
          <image x="0" y="{bar_h}" width="{card_w}" height="{img_h}" preserveAspectRatio="xMidYMid slice" href="{data_uri}" xlink:href="{data_uri}" />
        </g>
        <rect x="0.5" y="0.5" width="{card_w - 1}" height="{total_h - 1}" rx="10" fill="none" stroke="#30363d" stroke-width="1" />
      </g>
    </g>"""


def generate_hero(quality: int = 68) -> Path:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    cards_markup = []
    for idx, (fname, label, x, y, rot, _delay, cls) in enumerate(CARD_SPECS):
        src = FRAMES_DIR / fname
        if not src.exists():
            raise FileNotFoundError(f"Missing hero frame: {src}")
        uri = encode_jpeg_data_uri(src, width=340, height=212, quality=quality)
        cards_markup.append(build_card_svg(uri, label, x, y, rot, cls, idx))

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1200 420" width="1200" height="420" role="img" aria-label="Louay Hamdi — building my own browser, shipping full-stack apps, coding from Tunisia">
  <defs>
    <clipPath id="hero-canvas-clip">
      <rect x="0" y="0" width="1200" height="420" rx="16" />
    </clipPath>

    <filter id="glow-blur" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="60" />
    </filter>

    <filter id="card-shadow" x="-15%" y="-15%" width="130%" height="140%">
      <feDropShadow dx="0" dy="14" stdDeviation="12" flood-color="#000000" flood-opacity="0.55" />
    </filter>

    <clipPath id="type-clip-1">
      <rect x="70" y="246" width="0" height="48">
        <animate attributeName="width" dur="12s" repeatCount="indefinite"
                 keyTimes="0;0.10;0.27;0.32;1" values="0;900;900;0;0" />
      </rect>
    </clipPath>

    <clipPath id="type-clip-2">
      <rect x="70" y="246" width="0" height="48">
        <animate attributeName="width" dur="12s" repeatCount="indefinite"
                 keyTimes="0;0.333;0.433;0.60;0.653;1" values="0;0;900;900;0;0" />
      </rect>
    </clipPath>

    <clipPath id="type-clip-3">
      <rect x="70" y="246" width="0" height="48">
        <animate attributeName="width" dur="12s" repeatCount="indefinite"
                 keyTimes="0;0.666;0.766;0.933;0.986;1" values="0;0;900;900;0;0" />
      </rect>
    </clipPath>
  </defs>

  <style>
    .orb-amber {{
      animation: drift-amber 14s ease-in-out infinite alternate;
    }}
    .orb-blue {{
      animation: drift-blue 14s ease-in-out infinite alternate;
    }}
    .float-a {{
      animation: bob 6s ease-in-out infinite alternate;
      animation-delay: 0s;
    }}
    .float-b {{
      animation: bob 6s ease-in-out infinite alternate;
      animation-delay: -2s;
    }}
    .float-c {{
      animation: bob 6s ease-in-out infinite alternate;
      animation-delay: -4s;
    }}
    @keyframes drift-amber {{
      0%   {{ transform: translate(0px, 0px); }}
      100% {{ transform: translate(38px, -24px); }}
    }}
    @keyframes drift-blue {{
      0%   {{ transform: translate(0px, 0px); }}
      100% {{ transform: translate(-36px, 26px); }}
    }}
    @keyframes bob {{
      0%   {{ transform: translateY(0px); }}
      100% {{ transform: translateY(-10px); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      * {{ animation: none !important; }}
    }}
  </style>

  <g clip-path="url(#hero-canvas-clip)">
    <!-- Canvas Background -->
    <rect x="0" y="0" width="1200" height="420" fill="#0d1117" rx="16" />

    <!-- Subtle Ambient Drifting Glows -->
    <circle class="orb-amber" cx="250" cy="140" r="190" fill="#f59e0b" fill-opacity="0.18" filter="url(#glow-blur)" />
    <circle class="orb-blue" cx="930" cy="270" r="210" fill="#3b82f6" fill-opacity="0.14" filter="url(#glow-blur)" />

    <!-- Floating Live App Collage (Right Side) -->
    {"".join(cards_markup)}

    <!-- Left Edge Legibility Wash -->
    <rect x="0" y="0" width="640" height="420" fill="#0d1117" fill-opacity="0.28" />

    <!-- Left Typography -->
    <text x="70" y="135" fill="#8b949e" font-family="ui-monospace, Consolas, monospace" font-size="26">hi, i'm</text>
    <text x="66" y="215" fill="#f0f6fc" font-family="'Segoe UI', system-ui, -apple-system, sans-serif" font-size="78" font-weight="800" letter-spacing="-1.5">Louay Hamdi</text>

    <!-- Typing Phrases -->
    <text x="70" y="280" fill="#f59e0b" font-family="ui-monospace, Consolas, monospace" font-size="30" font-weight="600" clip-path="url(#type-clip-1)">building my own browser.</text>
    <text x="70" y="280" fill="#f59e0b" font-family="ui-monospace, Consolas, monospace" font-size="30" font-weight="600" clip-path="url(#type-clip-2)">shipping full-stack apps.</text>
    <text x="70" y="280" fill="#f59e0b" font-family="ui-monospace, Consolas, monospace" font-size="30" font-weight="600" clip-path="url(#type-clip-3)">coding from Tunisia.</text>
  </g>

  <rect x="0.5" y="0.5" width="1199" height="419" rx="16" fill="none" stroke="#21262d" stroke-width="1" />
</svg>
"""
    out_path = ASSETS_DIR / "hero.svg"
    out_path.write_text(svg, encoding="utf-8")
    ET.fromstring(svg)  # Validate XML well-formedness
    return out_path


def main() -> int:
    for q in (72, 62, 52):
        out = generate_hero(quality=q)
        sz = out.stat().st_size
        print(f"hero.svg (q={q}): {sz/1024:.1f} KB")
        if sz <= MAX_HERO_BYTES:
            return 0
    print("WARNING: hero.svg exceeds 300 KB")
    return 1


if __name__ == "__main__":
    sys.exit(main())
