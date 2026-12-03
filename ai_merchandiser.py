"""
Zhoryx Viral Indian Trend Hunter & Copywriter (Gemini Primary + Automatic Multi-Model Backup).
Uses your upgraded Gemini API (`gemini-2.5-flash` -> `gemini-2.5-flash-lite` -> `gemini-2.0-flash`)
as the #1 primary brain, chunked cleanly in batches of 5 so 10+ products run smoothly every time!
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
    1. Try Google Gemini API FIRST (Primary) across 3 models with automatic retry backoff.
    2. Optional fallback to Groq only if Gemini is ever unreachable and GROQ_API_KEY is set.
    """
    errors: List[str] = []

    if config.GEMINI_API_KEY:
        for gem_model in GEMINI_MODELS:
            for attempt in range(3):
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
                    resp = requests.post(url, json=payload, timeout=60)
                    if resp.ok:
                        txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                        print(f"   ✨ Generated via Gemini ({gem_model})")
                        return _extract_json_payload(txt)
                    errors.append(f"Gemini {gem_model}: {resp.status_code} {resp.text[:140]}")
                    if resp.status_code in (429, 500, 503):
                        time.sleep(3 * (attempt + 1))
                        continue
                    break
                except Exception as exc:
                    errors.append(f"Gemini {gem_model} exc: {exc}")
                    break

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
                    print(f"   ⚡ Generated via Backup Groq ({model_id})")
                    return _extract_json_payload(txt)
                errors.append(f"Groq {model_id}: {resp.status_code} {resp.text[:160]}")
            except Exception as exc:
                errors.append(f"Groq {model_id} exc: {exc}")
            time.sleep(1.5)

    if not config.GROQ_API_KEY and not config.GEMINI_API_KEY:
        raise RuntimeError(
            "Missing AI API key! Add GROQ_API_KEY (or GEMINI_API_KEY) inside 'zhoryx_secrets' in Codemagic."
        )
    raise RuntimeError(f"All AI models were busy/unavailable: {' | '.join(errors[:4])}")


def _normalize_pick(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize LLM field names so 'name'/'title' never causes KeyError: 'short_name'."""
    if not isinstance(raw, dict):
        return {}
    short_name = (
        raw.get("short_name")
        or raw.get("name")
        or raw.get("title")
        or raw.get("product_name")
        or ""
    ).strip()
    if short_name.lower().startswith(config.STORE_NAME.lower()):
        short_name = short_name[len(config.STORE_NAME):].strip(" -–:")
    if not short_name:
        return {}

    queries = raw.get("meesho_search_queries") or raw.get("search_queries") or [short_name]
    if isinstance(queries, str):
        queries = [queries]

    prompts = raw.get("photo_prompts") or raw.get("image_prompts") or [f"{short_name} studio photo"]
    if isinstance(prompts, str):
        prompts = [prompts]

    summary = raw.get("summary") or f"Trending {short_name} by {config.STORE_NAME}."
    desc_html = raw.get("description_html") or raw.get("description") or f"<p>{summary}</p>"

    return {
        "short_name": short_name,
        "parent_category": raw.get("parent_category") or raw.get("category") or "Viral & Trending Gadgets",
        "sub_category": raw.get("sub_category") or raw.get("subcategory") or "",
        "new_sub_category_if_needed": raw.get("new_sub_category_if_needed"),
        "meesho_search_queries": [str(q).strip() for q in queries if str(q).strip()] or [short_name],
        "expected_meesho_price_inr": int(float(raw.get("expected_meesho_price_inr") or raw.get("price_inr") or 220)),
        "summary": str(summary),
        "description_html": str(desc_html),
        "seo_title": str(raw.get("seo_title") or f"Buy {short_name} Online India | {config.STORE_NAME}"),
        "seo_description": str(raw.get("seo_description") or summary),
        "photo_prompts": [str(p) for p in prompts],
    }


def _discover_batch(
    catalog_lookup: Dict[str, Any],
    existing_products: List[str],
    batch_count: int,
) -> List[Dict[str, Any]]:
    hierarchy_summary = {
        p["name"]: [s["name"] for s in p["subs"]]
        for p in catalog_lookup["parents"].values()
    }
    hierarchy_json = json.dumps(hierarchy_summary, ensure_ascii=False, indent=2)
    existing_json = json.dumps(existing_products[-150:], ensure_ascii=False)

    prompt = f"""You are India's #1 Viral E-Commerce & Meesho Dropshipping Product Hunter for '{config.STORE_NAME}' ({config.STORE_URL}).

CURRENT STORE CATEGORY -> SUB-CATEGORY TREE:
{hierarchy_json}

ALREADY PUBLISHED PRODUCTS (NEVER REPEAT OR CLOSELY DUPLICATE ANY OF THESE):
{existing_json}

YOUR MISSION:
Pick {batch_count} SUPER VIRAL, EYE-CATCHING, IMPULSE-BUY products trending massively right now in India (Instagram Reels viral gadgets, aesthetic 3D/RGB room lamps, luxury magnetic/skeleton watches, portable mini appliances, smart car gadgets, creator gear, clever daily problem-solvers) that are **100% widely sold on Meesho (`meesho.com`)**!

CRITICAL RULES:
1. Spread your {batch_count} picks across DIFFERENT categories/sub-categories so the store grows evenly!
2. EVERY object MUST include the exact key `"short_name"` starting with 1 emoji + magnetic luxury title (do NOT include 'Zhoryx' in `short_name`).
3. Provide `"meesho_search_queries"`: 3 search phrases ordered from specific to common Meesho seller title keywords.
4. Provide `"expected_meesho_price_inr"`: realistic typical Meesho wholesale price in ₹ (₹110 to ₹699).
5. Provide `"photo_prompts"`: 5 distinct studio/lifestyle prompts (no text/watermarks).

Return STRICT JSON object with key `"products"` containing {batch_count} objects:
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
      "summary": "Mesmerizing laser-engraved 3D galaxy crystal sphere on a warm natural wood USB LED base.",
      "description_html": "<p>Transform any bedroom or desk into a magical starry universe with the <strong>Zhoryx 3D Galaxy Crystal Ball Night Lamp</strong>.</p><ul><li><strong>3D Laser-Engraved Crystal:</strong> Ultra-clear K9 crystal sphere that never fades.</li><li><strong>Warm Soothing LED Glow:</strong> Eye-friendly warm light powered via USB.</li><li><strong>Perfect Gift Choice:</strong> Viral favourite for birthdays and room makeovers.</li></ul>",
      "seo_title": "Buy 3D Galaxy Crystal Ball Night Lamp Online India | Zhoryx",
      "seo_description": "Shop the viral Zhoryx 3D Galaxy Crystal Ball Night Lamp with Wooden LED Base at best price in India.",
      "photo_prompts": ["hero studio shot", "bedroom lifestyle shot", "macro crystal detail", "45 degree wooden base angle", "gift box flat lay"]
    }}
  ]
}}"""

    parsed = call_llm_json(prompt, temperature=0.85)
    raw_list = parsed if isinstance(parsed, list) else (parsed.get("products") or parsed.get("items") or [])
    valid_items: List[Dict[str, Any]] = []
    for item in raw_list:
        norm = _normalize_pick(item)
        if norm:
            valid_items.append(norm)
    return valid_items


def discover_ultra_trending_products(
    catalog_lookup: Dict[str, Any],
    existing_products: List[str],
    count: int = config.PRODUCTS_PER_RUN,
) -> List[Dict[str, Any]]:
    """
    Supports ANY product count (whether 3, 15, or 30+) by automatically chunking into
    clean batches of 5 so the AI never truncates JSON or drops fields!
    """
    total_wanted = max(1, min(60, int(count)))
    collected: List[Dict[str, Any]] = []
    running_existing = list(existing_products)

    while len(collected) < total_wanted:
        batch_size = min(5, total_wanted - len(collected))
        if total_wanted > 5:
            print(f"   🧠 Generating batch ({len(collected) + 1}–{len(collected) + batch_size} of {total_wanted})...")
        batch = _discover_batch(catalog_lookup, running_existing, batch_size)
        if not batch:
            break
        for b in batch:
            full_t = f"{config.STORE_NAME} {b['short_name']}"
            if full_t.lower() not in {x.lower() for x in running_existing}:
                collected.append(b)
                running_existing.append(full_t)
                if len(collected) >= total_wanted:
                    break
        time.sleep(1.0)

    return collected
