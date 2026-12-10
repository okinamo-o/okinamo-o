"""Capture animated mini-browser GIF previews of live web applications."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
FRAMES_DIR = REPO_ROOT.parent / "frames"

AD_BLOCK_SUBSTRINGS = (
    "adsterra",
    "highperformanceformat",
    "profitablecpm",
    "effectivegatecpm",
    "popads",
    "propeller",
    "googlesyndication",
    "doubleclick",
    "invoke.js",
)

SITES: List[Tuple[str, str, str]] = [
    ("pulse-arena", "https://ultrapulsearena.vercel.app/", "ultrapulsearena.vercel.app"),
    ("terramanhwa", "https://terramanhwa.vercel.app", "terramanhwa.vercel.app"),
    ("gym-app", "https://gym-app-one-lilac.vercel.app", "gym-app-one-lilac.vercel.app"),
    ("dlilek-mlak", "https://dlilek-mlak.vercel.app", "dlilek-mlak.vercel.app"),
]

TARGET_WIDTH = 760
BAR_HEIGHT = 34
CORNER_RADIUS = 12
OUTER_BG = (13, 17, 23)       # #0d1117
BAR_BG = (28, 33, 40)         # #1c2128
PILL_BG = (17, 22, 29)        # #11161d
BORDER_COL = (48, 54, 61)     # #30363d
TEXT_COL = (139, 148, 158)    # #8b949e
MAX_GIF_BYTES = 4 * 1024 * 1024


def load_ui_font(size: int = 14) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ):
        if os.path.exists(candidate):
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def build_window_chrome_mask(width: int, height: int, radius: int) -> Image.Image:
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([(0, 0), (width - 1, height - 1)], radius=radius, fill=255)
    return mask


def build_chrome_header(width: int, label: str, font: ImageFont.ImageFont) -> Image.Image:
    bar = Image.new("RGB", (width, BAR_HEIGHT), BAR_BG)
    draw = ImageDraw.Draw(bar)

    # Traffic-light dots
    dots = [(18, (255, 95, 87)), (36, (254, 188, 46)), (54, (40, 200, 64))]
    for cx, color in dots:
        draw.ellipse([(cx - 5, 12), (cx + 5, 22)], fill=color)

    # Centered URL pill
    pill_w = min(380, width - 170)
    pill_x0 = (width - pill_w) // 2
    pill_x1 = pill_x0 + pill_w
    draw.rounded_rectangle([(pill_x0, 6), (pill_x1, BAR_HEIGHT - 6)], radius=6, fill=PILL_BG)

    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (width - tw) // 2
    ty = (BAR_HEIGHT - th) // 2 - bbox[1]
    draw.text((tx, ty), label, fill=TEXT_COL, font=font)

    # Subtle bottom separator
    draw.line([(0, BAR_HEIGHT - 1), (width, BAR_HEIGHT - 1)], fill=BORDER_COL, width=1)
    return bar


def frame_screenshot(raw_png: bytes, header: Image.Image, mask: Image.Image, target_w: int) -> Image.Image:
    src = Image.open(io.BytesIO(raw_png)).convert("RGB")
    scaled_h = round(src.height * (target_w / src.width))
    content = src.resize((target_w, scaled_h), Image.Resampling.LANCZOS)

    total_h = BAR_HEIGHT + scaled_h
    canvas = Image.new("RGB", (target_w, total_h), OUTER_BG)

    win = Image.new("RGB", (target_w, total_h), OUTER_BG)
    win.paste(header, (0, 0))
    win.paste(content, (0, BAR_HEIGHT))
    canvas.paste(win, (0, 0), mask=mask)
    return canvas


def is_challenge_page(page: Page) -> bool:
    try:
        title = (page.title() or "").lower()
        text = (page.locator("body").inner_text(timeout=3000) or "").lower()[:1500]
    except Exception:
        return False
    markers = (
        "just a moment",
        "verify you are human",
        "attention required! | cloudflare",
        "checking your browser before accessing",
        "cf-browser-verification",
    )
    return any(m in title or m in text for m in markers)


def dismiss_cookie_or_overlays(page: Page) -> None:
    try:
        page.evaluate(
            """() => {
                const selectors = [
                    '[class*="cookie" i] button',
                    '[id*="cookie" i] button',
                    'button[aria-label*="close" i]',
                ];
                for (const sel of selectors) {
                    document.querySelectorAll(sel).forEach(el => {
                        const txt = (el.innerText || '').toLowerCase();
                        if (txt.includes('accept') || txt.includes('agree') || txt.includes('close') || txt.includes('dismiss')) {
                            el.click();
                        }
                    });
                }
            }"""
        )
    except Exception:
        pass


def save_optimized_gif(
    frames: List[Image.Image],
    out_path: Path,
    duration_ms: int = 80,
    max_bytes: int = MAX_GIF_BYTES,
) -> Tuple[int, int, int]:
    """Quantize and save GIF, automatically trimming if it exceeds max_bytes."""
    attempts = [
        (frames, 128, 1.0),
        (frames[::2], 128, 1.0),
        (frames[::2], 96, 0.90),
        (frames[::3], 64, 0.85),
    ]
    for candidate_frames, colors, scale in attempts:
        if not candidate_frames:
            continue
        processed: List[Image.Image] = []
        for f in candidate_frames:
            im = f
            if scale < 1.0:
                nw = round(f.width * scale)
                nh = round(f.height * scale)
                im = f.resize((nw, nh), Image.Resampling.LANCZOS)
            processed.append(
                im.quantize(
                    colors=colors,
                    method=Image.Quantize.MEDIANCUT,
                    dither=Image.Dither.NONE,
                )
            )
        dur = duration_ms if len(candidate_frames) == len(frames) else int(duration_ms * (len(frames) / len(candidate_frames)))
        processed[0].save(
            out_path,
            save_all=True,
            append_images=processed[1:],
            duration=min(dur, 140),
            loop=0,
            optimize=True,
        )
        size = out_path.stat().st_size
        if size <= max_bytes:
            return size, len(processed), colors
    return out_path.stat().st_size, len(frames), 64


def capture_site(slug: str, url: str, label: str, font: ImageFont.ImageFont) -> bool:
    print(f"[{slug}] Capturing {url} ...")
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)

        def block_ads(route: Route) -> None:
            req_url = route.request.url.lower()
            if any(sub in req_url for sub in AD_BLOCK_SUBSTRINGS):
                route.abort()
            else:
                route.continue_()

        context.route("**/*", block_ads)
        page = context.new_page()

        def close_popups(new_page: Page) -> None:
            if new_page != page:
                try:
                    new_page.close()
                except Exception:
                    pass

        context.on("page", close_popups)

        try:
            page.goto(url, wait_until="networkidle", timeout=45000)
        except Exception:
            try:
                page.goto(url, wait_until="load", timeout=45000)
            except Exception as exc:
                print(f"[{slug}] ERROR loading page: {exc}")
                browser.close()
                return False

        page.wait_for_timeout(3500)
        if is_challenge_page(page):
            print(f"[{slug}] SKIPPED: Challenge/CAPTCHA detected.")
            browser.close()
            return False

        dismiss_cookie_or_overlays(page)
        page.wait_for_timeout(500)

        # Save clean 400px JPEG of first frame for hero collage
        first_png = page.screenshot(type="png")
        hero_img = Image.open(io.BytesIO(first_png)).convert("RGB")
        hero_h = round(hero_img.height * (400 / hero_img.width))
        hero_img.resize((400, hero_h), Image.Resampling.LANCZOS).save(
            FRAMES_DIR / f"{slug}.jpg", "JPEG", quality=72, optimize=True
        )

        # Also save a debug preview of first frame
        raw_frames: List[bytes] = [first_png] * 10

        scroll_height = page.evaluate("() => document.body.scrollHeight")
        max_scroll = max(0, min(1400, scroll_height - 800))

        if slug == "dlilek-mlak":
            # Interactive game: hold on host setup, click Start, then capture game board & lucky box selection
            try:
                play_btn = page.locator("button:has-text('ابدأ اللعبة')").first
                if play_btn.count() > 0 and play_btn.is_visible():
                    play_btn.click(timeout=5000)
                    page.wait_for_timeout(1200)
                    for _ in range(14):
                        page.wait_for_timeout(100)
                        raw_frames.append(page.screenshot(type="png"))
                    # Click chest #7 or #1 to select lucky box onto center podium
                    chest = page.locator("button").filter(has_text="7").first
                    if chest.count() > 0 and chest.is_visible():
                        chest.click(timeout=3000)
                        page.wait_for_timeout(1000)
                        for _ in range(14):
                            page.wait_for_timeout(100)
                            raw_frames.append(page.screenshot(type="png"))
                    # Use the rich game board screenshot for the hero collage
                    board_img = Image.open(io.BytesIO(raw_frames[-1])).convert("RGB")
                    bh = round(board_img.height * (400 / board_img.width))
                    board_img.resize((400, bh), Image.Resampling.LANCZOS).save(
                        FRAMES_DIR / f"{slug}.jpg", "JPEG", quality=72, optimize=True
                    )
            except Exception as exc:
                print(f"[{slug}] Interactive capture note: {exc}")
        elif max_scroll >= 160:
            for y in range(40, max_scroll + 1, 40):
                page.evaluate("(pos) => window.scrollTo(0, pos)", y)
                page.wait_for_timeout(60)
                raw_frames.append(page.screenshot(type="png"))
            raw_frames.extend([raw_frames[-1]] * 8)

        browser.close()

    header = build_chrome_header(TARGET_WIDTH, label, font)
    sample_content = Image.open(io.BytesIO(raw_frames[0]))
    scaled_h = round(sample_content.height * (TARGET_WIDTH / sample_content.width))
    mask = build_window_chrome_mask(TARGET_WIDTH, BAR_HEIGHT + scaled_h, CORNER_RADIUS)

    framed = [frame_screenshot(png, header, mask, TARGET_WIDTH) for png in raw_frames]
    # Save first and mid framed PNGs in scratch for visual inspection
    framed[0].save(FRAMES_DIR / f"{slug}_first.png")
    framed[len(framed) // 2].save(FRAMES_DIR / f"{slug}_mid.png")

    out_gif = ASSETS_DIR / f"{slug}.gif"
    size_bytes, count, colors = save_optimized_gif(framed, out_gif)
    print(f"[{slug}] Saved {out_gif.name}: {size_bytes/1024:.1f} KB ({count} frames, {colors} colors)")
    return True


def main() -> int:
    font = load_ui_font(14)
    only = set(sys.argv[1:])
    targets = [s for s in SITES if not only or s[0] in only]
    results = {}
    for slug, url, label in targets:
        results[slug] = capture_site(slug, url, label, font)
    print("Summary:", results)
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
