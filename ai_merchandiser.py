"""
Zhoryx Viral Indian Trend Hunter & Copywriter (Groq Primary + Multi-Model Gemini Fallback).
Uses Groq LPU (`llama-3.3-70b-versatile` / `openai/gpt-oss-120b`) at ~400 tokens/sec so you NEVER
get stuck on Google Gemini 503 high-demand spikes, with automatic multi-model failover!
"""

import json
import re
import time
from typing import Any, Dict, List
import requests

import config

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
]
GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]


def scrape_public_store_products() -> List[str]:
    """Read live https://zhoryx.store.shoopy.in/ pages so the AI never duplicates existing products."""
    products: List[str] = []
    try:
        resp = requests.get(config.STORE_URL, timeout=20)
        pushes = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', resp.text)
        joined = "".join(pushes).encode("utf-8").decode("unicode_escape", "ignore")

        cat_slugs = list(dict.fromkeys(re.findall(r'"href":"/categories/([a-z0-9-]+)"', joined)))
        blobs = [joined]
        for slug in cat_slugs[:12]:
            try:
                ch = requests.get(f"{config.STORE_URL}/categories/{slug}", timeout=15).text
                cp = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', ch)
                blobs.append("".join(cp).encode("utf-8").decode("unicode_escape", "ignore"))
            except Exception:
                pass

        for blob in blobs:
            for m in re.finditer(r'"display_name":"([^"]+)"', blob):
                pname = m.group(1)
                if pname not in products:
                    products.append(pname)
    except Exception as exc:
        print(f"[info] Public storefront scan note: {exc}")
    return products


def _extract_json_payload(raw_text: str) -> Any:
    """Safely parse JSON object or array even if wrapped in markdown code fences."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.I)
    try:
        return json.loads(cleaned)
    except Exception:
        m_obj = re.search(r"\{.*\}", cleaned, re.S)
        if m_obj:
            return json.loads(m_obj.group(0))
        m_arr = re.search(r"\[.*\]", cleaned, re.S)
        if m_arr:
            return json.loads(m_arr.group(0))
        raise


def call_llm_json(prompt: str, temperature: float = 0.8) -> Any:
    """
    1. Try Groq API first across 4 ultra-fast production models (if GROQ_API_KEY is set).
    2. Automatically fall back to Gemini across 3 models with backoff (if GEMINI_API_KEY is set).
    """
    errors: List[str] = []

    if config.GROQ_API_KEY:
        headers = {
            "Authorization": f"Bearer {config.GROQ_API_KEY}",
            "Content-Type": "application/json",
        }
        for model_id in GROQ_MODELS:
            try:
                body = {
                    "model": model_id,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a JSON-only API. Respond ONLY with valid JSON matching the requested schema.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                }
                resp = requests.post(GROQ_CHAT_URL, headers=headers, json=body, timeout=45)
                if resp.ok:
                    txt = resp.json()["choices"][0]["message"]["content"]
                    print(f"   ⚡ Generated via Groq ({model_id})")
                    return _extract_json_payload(txt)
                errors.append(f"Groq {model_id}: {resp.status_code} {resp.text[:160]}")
            except Exception as exc:
                errors.append(f"Groq {model_id} exc: {exc}")
            time.sleep(1.5)

    if config.GEMINI_API_KEY:
        for gem_model in GEMINI_MODELS:
            for attempt in range(2):
                try:
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/"
                        f"{gem_model}:generateContent?key={config.GEMINI_API_KEY}"
                    )
                    payload = {
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": temperature,
                            "responseMimeType": "application/json",
                        },
                    }
                    resp = requests.post(url, json=payload, timeout=55)
                    if resp.ok:
                        txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                        print(f"   ✨ Generated via Gemini ({gem_model})")
                        return _extract_json_payload(txt)
                    errors.append(f"Gemini {gem_model}: {resp.status_code} {resp.text[:140]}")
                    if resp.status_code in (429, 500, 503):
                        time.sleep(4 * (attempt + 1))
                        continue
                    break
                except Exception as exc:
                    errors.append(f"Gemini {gem_model} exc: {exc}")
                    break

    if not config.GROQ_API_KEY and not config.GEMINI_API_KEY:
        raise RuntimeError(
            "Missing AI API key! Add GROQ_API_KEY (or GEMINI_API_KEY) inside 'zhoryx_secrets' in Codemagic."
        )
    raise RuntimeError(f"All AI models were busy/unavailable: {' | '.join(errors[:4])}")


def discover_ultra_trending_products(
    catalog_lookup: Dict[str, Any],
    existing_products: List[str],
    count: int = config.PRODUCTS_PER_RUN,
) -> List[Dict[str, Any]]:
    """
    Pick `count` ULTRA-TRENDING, eye-catching Indian viral products widely sold on Meesho,
    mapped cleanly into your Parent Category -> Sub-Category tree!
    """
    hierarchy_summary = {
        p["name"]: [s["name"] for s in p["subs"]]
        for p in catalog_lookup["parents"].values()
    }
    hierarchy_json = json.dumps(hierarchy_summary, ensure_ascii=False, indent=2)
    existing_json = json.dumps(existing_products[-120:], ensure_ascii=False)

    prompt = f"""You are India's #1 Viral E-Commerce & Meesho Dropshipping Product Hunter for '{config.STORE_NAME}' ({config.STORE_URL}).

CURRENT STORE CATEGORY -> SUB-CATEGORY TREE:
{hierarchy_json}

ALREADY PUBLISHED PRODUCTS (NEVER REPEAT OR CLOSELY DUPLICATE ANY OF THESE):
{existing_json}

YOUR MISSION:
Pick {count} SUPER VIRAL, EYE-CATCHING, IMPULSE-BUY products trending massively right now in India (Instagram Reels viral gadgets, aesthetic 3D/RGB room lamps, luxury magnetic/skeleton watches, portable mini appliances, smart car gadgets, creator gear, clever daily problem-solvers) that are **100% widely sold on Meesho (`meesho.com`)**!

CRITICAL RULES:
1. Spread your {count} picks across DIFFERENT categories/sub-categories so the store grows evenly!
2. For EVERY product, provide `meesho_search_queries`: 3 search phrases ordered from specific to common Meesho seller title keywords so our Meesho price-scanner easily finds rated listings on Meesho!
3. Provide `expected_meesho_price_inr`: realistic typical Meesho price in ₹ (usually ₹120 to ₹650).
4. `short_name`: Start with 1 eye-catching emoji + magnetic luxury product name (DO NOT write 'Zhoryx' in `short_name` — Shoopy prepends 'Zhoryx' automatically). Example:
   - "🔮 3D Galaxy Crystal Ball Night Lamp with Warm Wooden Base"
   - "⌚ Luxury Starry-Sky Rose Gold Magnetic Mesh Watch for Women"
   - "🥤 Portable USB Rechargeable 6-Blade Mini Smoothie Blender"
5. `photo_prompts`: Provide **EXACTLY 5** distinct commercial photography prompts (Hero studio shot, Lifestyle shot, Macro detail shot, 45-degree clean angle, Flat-lay presentation; NO text/watermarks).

Return a STRICT JSON object with key `"products"` containing an array of {count} objects:
{{
  "products": [
    {{
      "short_name": "🔮 3D Galaxy Crystal Ball Night Lamp with Wooden LED Base",
      "parent_category": "Home Decor Products",
      "sub_category": "3D Crystal & Touch Table Lamps",
      "new_sub_category_if_needed": null,
      "meesho_search_queries": [
        "3D galaxy crystal ball night lamp wooden base",
        "3d crystal ball night lamp led",
        "crystal ball lamp"
      ],
      "expected_meesho_price_inr": 175,
      "summary": "Mesmerizing laser-engraved 3D galaxy crystal sphere on a warm natural wood USB LED base — the ultimate aesthetic room decor & gift.",
      "description_html": "<p>Transform any bedroom or desk into a magical starry universe with the <strong>Zhoryx 3D Galaxy Crystal Ball Night Lamp</strong>.</p><ul><li><strong>3D Laser-Engraved Crystal:</strong> Ultra-clear K9 crystal sphere that never fades.</li><li><strong>Warm Soothing LED Glow:</strong> Eye-friendly warm light powered via any USB port or adapter.</li><li><strong>Perfect Gift Choice:</strong> Viral favourite for birthdays, anniversaries, and aesthetic room makeovers.</li><li><strong>In the Box:</strong> 1x 3D Crystal Sphere, 1x Solid Wood LED Base with USB Cable.</li></ul>",
      "seo_title": "Buy 3D Galaxy Crystal Ball Night Lamp Online India | Zhoryx",
      "seo_description": "Shop the viral Zhoryx 3D Galaxy Crystal Ball Night Lamp with Wooden LED Base. Best price in India with fast delivery.",
      "photo_prompts": ["...", "...", "...", "...", "..."]
    }}
  ]
}}"""

    parsed = call_llm_json(prompt, temperature=0.85)
    if isinstance(parsed, list):
        return parsed
    return parsed.get("products") or []
