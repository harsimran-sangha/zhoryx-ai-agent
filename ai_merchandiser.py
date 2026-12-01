"""
Zhoryx Viral Indian Trend Hunter & Copywriter (Powered by Gemini 2.5 Flash + Google Search).
Discovers ultra-viral, eye-catching Indian Reels/COD products that are readily available on Meesho,
maps them into your Parent Category -> Sub-Category hierarchy, and writes 5 distinct studio photo prompts!
"""

import json
import re
from typing import Any, Dict, List
import requests

import config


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


def discover_ultra_trending_products(
    catalog_lookup: Dict[str, Any],
    existing_products: List[str],
    count: int = config.PRODUCTS_PER_RUN,
) -> List[Dict[str, Any]]:
    """
    Use Gemini 2.5 Flash to pick `count` ULTRA-TRENDING, eye-catching Indian viral products
    (widely stocked on Meesho at great wholesale prices), complete with:
      - 3 Meesho search queries (exact -> medium -> broad) so Meesho search ALWAYS hits!
      - Parent Category + Sub-Category mapping (or optional new sub-category)
      - Scroll-stopping Zhoryx emoji title + conversion HTML copy
      - 5 distinct commercial studio & lifestyle photography prompts!
    """
    if not config.GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is missing! Add it in Codemagic Environment Variables ('zhoryx_secrets')."
        )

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
2. For EVERY product, provide `meesho_search_queries`: 3 search phrases ordered from specific to common Meesho seller title keywords so our Meesho price-scanner easily finds dozens of rated listings on Meesho!
3. Provide `expected_meesho_price_inr`: realistic typical Meesho price in ₹ (usually ₹120 to ₹650) so our price-filter ignores ₹50 spare cables/cases.
4. `short_name`: Start with 1 eye-catching emoji + magnetic luxury product name (DO NOT write 'Zhoryx' in `short_name` — Shoopy prepends 'Zhoryx' automatically). Example:
   - "🔮 3D Galaxy Crystal Ball Night Lamp with Warm Wooden Base"
   - "⌚ Luxury Starry-Sky Rose Gold Magnetic Mesh Watch for Women"
   - "🥤 Portable USB Rechargeable 6-Blade Mini Smoothie Blender"
5. `photo_prompts`: Provide **EXACTLY 5** distinct, breathtaking commercial photography prompts for this exact product:
   - Prompt 1: Scroll-stopping hero studio shot on sleek luxury pedestal with dramatic soft rim lighting
   - Prompt 2: Real-life aesthetic Indian modern home / desk / wrist lifestyle in-action shot
   - Prompt 3: Close-up macro detail shot highlighting premium material, LED glow, texture, or blades/dial
   - Prompt 4: Clean 45-degree studio white/marble background showcase angle
   - Prompt 5: Aesthetic flat-lay / gift-worthy studio presentation shot
   *(STRICTLY NO text, NO words, NO watermarks in any photo prompt!)*

Return STRICT JSON array of {count} objects matching this exact schema:
[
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
    "photo_prompts": [
      "...",
      "...",
      "...",
      "...",
      "..."
    ]
  }}
]"""

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={config.GEMINI_API_KEY}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.85,
            "responseMimeType": "application/json",
        },
    }
    resp = requests.post(url, json=payload, timeout=60)
    if not resp.ok:
        raise RuntimeError(f"Gemini Trend Discovery failed ({resp.status_code}): {resp.text[:400]}")

    raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    items = json.loads(raw_text)
    return items if isinstance(items, list) else items.get("products", [])
