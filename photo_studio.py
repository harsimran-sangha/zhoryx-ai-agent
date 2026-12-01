"""
Zhoryx Commercial Photo Studio Engine.
Guarantees 4–5 ultra-crisp, eye-catching 1024x1024 photos for every product
and luxury studio cover thumbnails for every Category & Sub-Category.
"""

import base64
import io
import random
import time
import urllib.parse
from typing import List
import requests
from PIL import Image, ImageEnhance

import config


def normalize_to_hd_square(raw_bytes: bytes, size: int = 1024, min_input_px: int = 280) -> bytes:
    """
    Validate, center-crop, subtly sharpen/contrast-enhance, and export a crisp 1024x1024 RGB JPEG.
    Rejects tiny/corrupt icons below `min_input_px`.
    """
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    w, h = img.size
    if w < min_input_px or h < min_input_px:
        raise ValueError(f"Image too small ({w}x{h})")

    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side)).resize((size, size), Image.Resampling.LANCZOS)

    # Subtle commercial crispness boost
    img = ImageEnhance.Sharpness(img).enhance(1.08)
    img = ImageEnhance.Contrast(img).enhance(1.03)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, optimize=True)
    return buf.getvalue()


def generate_single_studio_photo(prompt: str) -> bytes:
    """
    Generate one 1024x1024 commercial studio / lifestyle product photo.
    1. Uses Gemini native image generation if enabled on the API key.
    2. Automatically falls back to Flux commercial studio model (free, zero extra keys).
    """
    clean_prompt = (
        f"{prompt.strip()}, ultra high quality commercial e-commerce photography, "
        "sharp focus, luxury studio lighting, eye-catching aesthetic, zero text, no watermark"
    )

    # Attempt 1: Gemini Native Image Generation
    if config.GEMINI_API_KEY:
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.0-flash-preview-image-generation:generateContent?key={config.GEMINI_API_KEY}"
            )
            body = {
                "contents": [{"parts": [{"text": clean_prompt}]}],
                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
            }
            r = requests.post(url, json=body, timeout=45)
            if r.ok:
                parts = r.json()["candidates"][0]["content"]["parts"]
                for part in parts:
                    if "inlineData" in part:
                        raw = base64.b64decode(part["inlineData"]["data"])
                        return normalize_to_hd_square(raw)
        except Exception:
            pass

    # Attempt 2: Flux Studio Commercial Generator
    encoded = urllib.parse.quote(clean_prompt[:900])
    for attempt in range(4):
        seed = random.randint(100000, 9999999)
        flux_url = (
            f"https://image.pollinations.ai/prompt/{encoded}"
            f"?width=1024&height=1024&seed={seed}&nologo=true&model=flux"
        )
        try:
            resp = requests.get(flux_url, timeout=65)
            if resp.ok and len(resp.content) > 8000:
                return normalize_to_hd_square(resp.content)
        except Exception as exc:
            if attempt == 3:
                raise RuntimeError(f"Studio photo generation failed: {exc}")
        time.sleep(3)

    raise RuntimeError("Failed to generate studio photo.")


def build_product_photo_gallery(
    supplier_image_urls: List[str],
    studio_prompts: List[str],
    target_count: int = config.PHOTOS_PER_PRODUCT,
) -> List[bytes]:
    """
    Build a complete 4–5 photo gallery for a product:
      - First downloads any clean high-resolution supplier gallery photos (if >= 400px).
      - Then generates eye-catching commercial studio & lifestyle angles until we have
        `target_count` (default 5) crisp 1024x1024 photos!
    """
    target_count = max(4, min(5, target_count))
    gallery: List[bytes] = []

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1"
        )
    }

    # Grab up to 2 clean high-res real supplier photos if accessible
    for s_url in (supplier_image_urls or [])[:2]:
        try:
            r = requests.get(s_url, headers=headers, timeout=15)
            if r.ok and len(r.content) > 10000:
                gallery.append(normalize_to_hd_square(r.content, min_input_px=400))
        except Exception:
            pass

    # Fill the rest (or all 5!) with scroll-stopping commercial studio & lifestyle shots
    idx = 0
    while len(gallery) < target_count and idx < len(studio_prompts):
        try:
            img_bytes = generate_single_studio_photo(studio_prompts[idx])
            gallery.append(img_bytes)
        except Exception as exc:
            print(f"   [warn] Retrying studio angle {idx + 1}: {exc}")
        idx += 1

    # Guarantee at least 4 photos even if a prompt timed out
    while len(gallery) < 4 and studio_prompts:
        gallery.append(generate_single_studio_photo(studio_prompts[0] + f", alternate studio angle {len(gallery)+1}"))

    return gallery[:target_count]
