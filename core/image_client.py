"""
core/image_client.py
────────────────────
Image generation client with multi-provider support and mandatory Pillow fallback.

Provider priority:
  1. HuggingFace Inference API
  2. Replicate (placeholder – easy to extend)
  3. Pillow local fallback (always works)
"""

import io
import math
import random
import textwrap
from pathlib import Path
from typing import Optional

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

import core.config as cfg
from core.logger import get_logger

log = get_logger("image_client")


# ── HuggingFace ───────────────────────────────────────────────────────────────

@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=3, max=15))
def _generate_via_huggingface(prompt: str) -> bytes:
    """Call HuggingFace Inference API, return raw PNG bytes."""
    api_url = f"https://api-inference.huggingface.co/models/{cfg.HF_IMAGE_MODEL}"
    headers = {"Authorization": f"Bearer {cfg.HF_API_KEY}"}
    payload = {"inputs": prompt, "options": {"wait_for_model": True}}
    response = requests.post(api_url, headers=headers, json=payload, timeout=60)
    if response.status_code != 200:
        raise RuntimeError(
            f"HuggingFace API error {response.status_code}: {response.text[:200]}"
        )
    content_type = response.headers.get("content-type", "")
    if "image" not in content_type:
        raise RuntimeError(f"HuggingFace returned non-image response: {content_type}")
    return response.content


# ── Pillow Fallback ───────────────────────────────────────────────────────────

def _generate_pillow_fallback(headline: str, source: str = "") -> bytes:
    """
    Generate a professional finance-themed image locally using Pillow.
    Returns PNG bytes.
    """
    from PIL import Image, ImageDraw, ImageFont

    WIDTH, HEIGHT = 1024, 576  # 16:9 ratio

    # ── Background ──────────────────────────────────────────────────────────
    img = Image.new("RGB", (WIDTH, HEIGHT), color=(10, 14, 28))
    draw = ImageDraw.Draw(img)

    # Dark gradient overlay (simulated by blending rectangles)
    for i in range(HEIGHT):
        alpha = int(20 * (i / HEIGHT))
        draw.line([(0, i), (WIDTH, i)], fill=(10 + alpha, 18 + alpha, 40 + alpha))

    # ── Subtle grid lines (finance chart effect) ─────────────────────────
    grid_color = (30, 50, 80)
    for x in range(0, WIDTH, 64):
        draw.line([(x, 0), (x, HEIGHT)], fill=grid_color, width=1)
    for y in range(0, HEIGHT, 48):
        draw.line([(0, y), (WIDTH, y)], fill=grid_color, width=1)

    # ── Decorative chart line ────────────────────────────────────────────
    chart_points = []
    base_y = HEIGHT - 100
    num_points = 30
    for i in range(num_points):
        x = int(60 + (WIDTH - 120) * i / (num_points - 1))
        noise = random.randint(-40, 40)
        trend = int(-60 * (i / num_points))  # upward trend
        y = base_y + noise + trend
        chart_points.append((x, y))
    if len(chart_points) > 1:
        draw.line(chart_points, fill=(0, 200, 120), width=3)

    # ── Top accent bar ───────────────────────────────────────────────────
    draw.rectangle([(0, 0), (WIDTH, 6)], fill=(0, 168, 255))

    # ── Logo / brand text ────────────────────────────────────────────────
    try:
        font_brand = ImageFont.truetype("arial.ttf", 18)
        font_headline = ImageFont.truetype("arialbd.ttf", 38)
        font_source = ImageFont.truetype("arial.ttf", 22)
        font_tag = ImageFont.truetype("arial.ttf", 16)
    except Exception:
        font_brand = ImageFont.load_default()
        font_headline = font_brand
        font_source = font_brand
        font_tag = font_brand

    # Brand badge
    draw.text((30, 20), "▶ FINANCE VISUAL NEWS", fill=(0, 168, 255), font=font_brand)

    # Bottom source bar
    draw.rectangle([(0, HEIGHT - 55), (WIDTH, HEIGHT)], fill=(0, 10, 30))
    if source:
        draw.text((30, HEIGHT - 40), f"SOURCE: {source.upper()}", fill=(100, 160, 220), font=font_source)
    draw.text((WIDTH - 160, HEIGHT - 40), "FINANCE AGENT", fill=(60, 100, 140), font=font_tag)

    # ── Headline text (wrapped) ───────────────────────────────────────────
    max_chars = 42
    wrapped = textwrap.fill(headline, width=max_chars)
    lines = wrapped.split("\n")

    total_text_height = len(lines) * 52
    start_y = (HEIGHT - 55 - total_text_height) // 2 + 10

    for i, line in enumerate(lines):
        y = start_y + i * 52
        # Shadow
        draw.text((32, y + 2), line, fill=(0, 0, 0), font=font_headline)
        # Main text
        draw.text((30, y), line, fill=(240, 240, 255), font=font_headline)

    # ── Timestamp badge ───────────────────────────────────────────────────
    from core.utils import today_str
    draw.text((30, HEIGHT - 78), today_str(), fill=(80, 120, 160), font=font_tag)

    # Convert to bytes
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ── Public API ────────────────────────────────────────────────────────────────

def generate_image(
    prompt: str,
    headline: str = "",
    source: str = "",
    output_path: Optional[Path] = None,
    provider: Optional[str] = None,
) -> Path:
    """
    Generate an image for the given prompt.

    Returns the Path to the saved PNG file.
    Always falls back to Pillow if external APIs fail.
    """
    provider = provider or cfg.IMAGE_PROVIDER
    image_bytes: Optional[bytes] = None

    # Try external provider first
    if provider == "huggingface" and cfg.HF_API_KEY:
        try:
            log.info(f"Generating image via HuggingFace | model={cfg.HF_IMAGE_MODEL}")
            image_bytes = _generate_via_huggingface(prompt)
            log.info("HuggingFace image generation succeeded")
        except Exception as e:
            log.warning(f"HuggingFace image generation failed: {e}. Using Pillow fallback.")

    # Pillow fallback (always)
    if image_bytes is None:
        log.info("Generating image via Pillow fallback")
        display_text = headline if headline else prompt
        image_bytes = _generate_pillow_fallback(display_text, source=source)

    # Save to file
    if output_path is None:
        from core.utils import today_str
        from core.config import OUTPUT_DIR
        output_path = OUTPUT_DIR / today_str() / "image.png"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(image_bytes)
    log.info(f"Image saved to {output_path}")
    return output_path
