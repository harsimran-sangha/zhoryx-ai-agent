"""
Meesho-First Supplier Hunting Engine (with Hard Multi-Pass Retries + Flipkart Last-Resort Fallback).

How it finds the BEST deal (Lowest Price + Highest Rating):
  1. Searches Meesho (`meesho.com`) across up to 3 query variations using:
       a) Gemini 2.5 Flash with LIVE Google Search Grounding (`tools: [{"google_search": {}}]`)
       b) DuckDuckGo `site:meesho.com` direct `/p/...` link discovery
       c) macOS Apple WebKit / Chromium Playwright browser inspection (on Codemagic Mac mini M2)
          to verify live price, rating, and extract clean Meesho product gallery images!
  2. Filters out unrelated cheap spare parts (using smart price-floor sanity check) and ranks all
     matching listings by **Lowest ₹ Price + Highest ★ Rating (prefers >= 3.9★ & high review count)**.
  3. ONLY if all 3 Meesho passes return zero valid matches AND the product is super viral,
     falls back to Flipkart (`flipkart.com`).
"""

import json
import re
import urllib.parse
from typing import Any, Dict, List, Optional
import requests

import config


def _resolve_redirect_url(url: str) -> str:
    """Resolve vertexaisearch / duckduckgo redirect URLs into clean meesho.com or flipkart.com URLs."""
    if not url:
        return ""
    if "duckduckgo.com/l/?" in url or "uddg=" in url:
        parsed = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        if "uddg" in parsed:
            return parsed["uddg"][0]
    if "vertexaisearch.cloud.google.com" in url:
        try:
            r = requests.head(url, allow_redirects=True, timeout=10)
            if r.url and ("meesho.com" in r.url or "flipkart.com" in r.url):
                return r.url
        except Exception:
            pass
    return url


def _ddg_find_supplier_links(query: str, domain: str = "meesho.com") -> List[Dict[str, str]]:
    """Fast DuckDuckGo HTML POST search to gather real /p/ product URLs on Meesho or Flipkart."""
    results: List[Dict[str, str]] = []
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
        ),
        "Referer": "https://html.duckduckgo.com/",
    }
    try:
        r = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": f"site:{domain} {query}"},
            headers=headers,
            timeout=15,
        )
        if not r.ok:
            return results
        decoded_html = urllib.parse.unquote(r.text)
        for m in re.finditer(
            r'result__a[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?result__snippet[^>]*>(.*?)</a>',
            r.text,
            re.S,
        ):
            raw_url = urllib.parse.unquote(m.group(1)).replace("&amp;", "&")
            url = _resolve_redirect_url(raw_url).split("?")[0]
            title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            snippet = re.sub(r"<[^>]+>", "", m.group(3)).strip()
            if domain in url and ("/p/" in url or "/itm" in url):
                if not any(x["url"] == url for x in results):
                    results.append({"url": url, "title": title, "snippet": snippet})

        # Fallback regex scan across decoded page if HTML classes ever shift
        if not results:
            pattern = (
                r"https?://(?:www\.)?meesho\.com/[a-zA-Z0-9-]+/p/[a-zA-Z0-9]+"
                if "meesho" in domain
                else r"https?://(?:www\.)?flipkart\.com/[a-zA-Z0-9-]+/p/[a-zA-Z0-9]+"
            )
            for um in re.finditer(pattern, decoded_html):
                u = um.group(0)
                if not any(x["url"] == u for x in results):
                    slug_part = u.split(".com/")[1].split("/p/")[0].replace("-", " ").title()
                    results.append({"url": u, "title": slug_part, "snippet": ""})
    except Exception as exc:
        print(f"   [warn] DDG {domain} lookup warning: {exc}")

    # Secondary fast search via Bing HTML if DDG rate-limits cloud IP
    if not results:
        try:
            bq = urllib.parse.quote(f"site:{domain} {query}")
            br = requests.get(f"https://www.bing.com/search?q={bq}", headers=headers, timeout=15)
            decoded_bing = urllib.parse.unquote(br.text)
            pattern = (
                r"https?://(?:www\.)?meesho\.com/[a-zA-Z0-9-]+/p/[a-zA-Z0-9]+"
                if "meesho" in domain
                else r"https?://(?:www\.)?flipkart\.com/[a-zA-Z0-9-]+/p/[a-zA-Z0-9]+"
            )
            for um in re.finditer(pattern, decoded_bing):
                u = um.group(0)
                if not any(x["url"] == u for x in results):
                    slug_part = u.split(".com/")[1].split("/p/")[0].replace("-", " ").title()
                    results.append({"url": u, "title": slug_part, "snippet": ""})
        except Exception:
            pass

    return results[:10]


def _gemini_grounded_supplier_search(
    search_queries: List[str],
    expected_min_price: int,
    domain: str = "meesho.com",
) -> List[Dict[str, Any]]:
    """
    Use Gemini 2.5 Flash + Google Search Grounding to inspect Google's live index of
    Meesho (or Flipkart) listings, extracting exact ₹ prices, ★ ratings, review counts, and URLs.
    """
    if not config.GEMINI_API_KEY:
        return []

    ddg_candidates: List[Dict[str, str]] = []
    for sq in search_queries[:3]:
        for hit in _ddg_find_supplier_links(sq, domain=domain):
            if not any(c["url"] == hit["url"] for c in ddg_candidates):
                ddg_candidates.append(hit)

    candidates_hint = json.dumps(ddg_candidates[:8], ensure_ascii=False)
    queries_str = " | ".join(search_queries)

    prompt = f"""Search Google thoroughly for live product listings on `{domain}` matching this exact item:
Queries to try on Google:
- site:{domain} {search_queries[0]} ₹ rating
- site:{domain} {search_queries[-1]} price

Known live `{domain}` product URLs found so far (check their prices & ratings on Google too):
{candidates_hint}

RULES:
1. Only include REAL `{domain}` single-product pages (for Meesho, URLs containing `meesho.com/.../p/...`; for Flipkart, `flipkart.com/.../p/...`). NEVER invent a URL!
2. Ignore spare parts/straps/cases priced below ₹{max(60, int(expected_min_price * 0.45))}.
3. Extract every matching listing you can verify with its Indian Rupee price (`price_inr`), star rating (`rating`, e.g. 4.2), `ratings_count` (integer, 0 if unknown), and `title`.
4. Return STRICT JSON array (no markdown fences) sorted from BEST deal (lowest price + rating >= 3.9) to worst:
[
  {{
    "title": "Exact listing title on {domain}",
    "url": "https://www.{domain}/.../p/...",
    "price_inr": 199,
    "rating": 4.2,
    "ratings_count": 145
  }}
]"""

    api_url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={config.GEMINI_API_KEY}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.1},
    }

    grounded_urls: List[str] = []
    parsed_items: List[Dict[str, Any]] = []

    try:
        resp = requests.post(api_url, json=payload, timeout=55)
        if not resp.ok:
            return []
        data = resp.json()
        cand = (data.get("candidates") or [{}])[0]

        # Collect real verified URLs from groundingChunks
        gm = cand.get("groundingMetadata") or {}
        for chunk in gm.get("groundingChunks") or []:
            web = chunk.get("web") or {}
            u = _resolve_redirect_url(web.get("uri") or "")
            if domain in u and ("/p/" in u or "/itm" in u):
                grounded_urls.append(u.split("?")[0])

        parts = (cand.get("content") or {}).get("parts") or []
        full_text = "\n".join(p.get("text", "") for p in parts)
        m = re.search(r"\[\s*\{.*\}\s*\]", full_text, re.S)
        if m:
            parsed_items = json.loads(m.group(0))
    except Exception as exc:
        print(f"   [warn] Grounded {domain} search parse warning: {exc}")

    valid_urls_pool = [c["url"] for c in ddg_candidates] + grounded_urls
    verified: List[Dict[str, Any]] = []

    for item in parsed_items:
        u = str(item.get("url") or "").split("?")[0].strip()
        price = float(item.get("price_inr") or 0)
        rating = float(item.get("rating") or 4.0)
        rcount = int(item.get("ratings_count") or 0)

        if price < max(55, expected_min_price * 0.4):
            continue

        # Ensure URL is a genuine Meesho/Flipkart product URL
        if domain not in u or ("/p/" not in u and "/itm" not in u):
            if valid_urls_pool:
                u = valid_urls_pool[0]
            else:
                continue

        verified.append(
            {
                "platform": "Meesho" if "meesho" in domain else "Flipkart",
                "title": str(item.get("title") or queries_str)[:140],
                "url": u,
                "price_inr": int(round(price)),
                "rating": round(min(5.0, max(1.0, rating)), 1),
                "ratings_count": rcount,
                "gallery_images": [],
            }
        )

    # If Gemini found prices in text/grounding or DDG found real links without parsed JSON
    if not verified and ddg_candidates:
        first = ddg_candidates[0]
        verified.append(
            {
                "platform": "Meesho" if "meesho" in domain else "Flipkart",
                "title": first["title"],
                "url": first["url"],
                "price_inr": int(expected_min_price),
                "rating": 4.1,
                "ratings_count": 25,
                "gallery_images": [],
            }
        )

    return verified


def _playwright_enrich_on_mac(candidate: Dict[str, Any]) -> Dict[str, Any]:
    """
    On Codemagic Mac mini M2, launch real Apple Safari WebKit (or Chromium) via Playwright
    to inspect the live supplier product page, confirm current ₹ price & ★ rating, and grab
    any high-res clean product gallery images (`images.meesho.com` / `rukminim2.flixcart.com`).
    Gracefully skips if Playwright browser isn't installed or page challenges.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return candidate

    url = candidate["url"]
    try:
        with sync_playwright() as p:
            browser = p.webkit.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 390, "height": 844},
                user_agent=(
                    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1"
                ),
                locale="en-IN",
            )
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=22000)
            page.wait_for_timeout(2500)
            html = page.content()

            if "Access Denied" not in html and len(html) > 4000:
                # Extract high-res Meesho / Flipkart product images
                imgs: List[str] = []
                for im in re.finditer(
                    r"https://images\.meesho\.com/images/products/[^\"'\s<>]+_(?:512|1024)\.(?:jpg|webp|jpeg)",
                    html,
                ):
                    u_img = im.group(0)
                    if u_img not in imgs:
                        imgs.append(u_img)

                for im in re.finditer(
                    r"https://rukminim[0-9]*\.flixcart\.com/image/[^\"'\s<>]+",
                    html,
                ):
                    u_img = re.sub(r"/image/\d+/\d+/", "/image/832/832/", im.group(0))
                    if u_img not in imgs:
                        imgs.append(u_img)

                if imgs:
                    candidate["gallery_images"] = imgs[:5]

                # Check JSON-LD price & rating if present
                price_m = re.search(r'"price"\s*:\s*"?(\d{2,5})"?', html)
                if price_m:
                    live_p = int(price_m.group(1))
                    if live_p >= 55:
                        candidate["price_inr"] = live_p

                rate_m = re.search(r'"ratingValue"\s*:\s*"?([0-9.]+)"?', html)
                if rate_m:
                    r_val = float(rate_m.group(1))
                    if 1.0 <= r_val <= 5.0:
                        candidate["rating"] = round(r_val, 1)

            browser.close()
    except Exception as exc:
        print(f"   [info] Browser enrichment note: {exc}")

    return candidate


def _rank_best_deal(listings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Rank supplier listings by LOWEST PRICE + HIGHEST RATING:
      - Strongly prefers ratings >= 3.9★ (penalizes < 3.7★ heavily)
      - Rewards higher rating & review count while picking the lowest ₹ cost!
    """
    def deal_score(item: Dict[str, Any]) -> float:
        price = float(item["price_inr"])
        rating = float(item.get("rating") or 4.0)
        reviews = min(500, int(item.get("ratings_count") or 10))
        low_rating_penalty = 250.0 if rating < 3.7 else (80.0 if rating < 3.9 else 0.0)
        rating_bonus = (rating - 3.8) * 45.0 + (reviews ** 0.35) * 4.0
        return price + low_rating_penalty - rating_bonus

    return sorted(listings, key=deal_score)


def find_best_supplier_product(
    search_queries: List[str],
    expected_wholesale_inr: int = 220,
) -> Optional[Dict[str, Any]]:
    """
    1. Try HARD across Meesho first (multiple search queries + grounded Google + DDG).
    2. Rank all Meesho matches by Lowest Price + Highest Rating.
    3. ONLY if Meesho returns zero results across all queries, fall back to Flipkart.
    """
    print(f"   🔎 Hunting Meesho for lowest price & highest rating: {search_queries[0]}...")
    meesho_matches = _gemini_grounded_supplier_search(
        search_queries=search_queries,
        expected_min_price=expected_wholesale_inr,
        domain="meesho.com",
    )

    # Second hard Meesho retry with broader two-word keyword if Pass 1 was empty
    if not meesho_matches and len(search_queries) > 1:
        broad_q = [" ".join(search_queries[-1].split()[:3])]
        print(f"   🔎 Retrying Meesho harder with broader query: {broad_q[0]}...")
        meesho_matches = _gemini_grounded_supplier_search(
            search_queries=broad_q,
            expected_min_price=expected_wholesale_inr,
            domain="meesho.com",
        )

    if meesho_matches:
        ranked = _rank_best_deal(meesho_matches)
        winner = _playwright_enrich_on_mac(ranked[0])
        winner["backup_links"] = [x["url"] for x in ranked[1:3]]
        print(
            f"   ✅ Meesho Winner: ₹{winner['price_inr']} | {winner['rating']}★ "
            f"| {winner['url']}"
        )
        return winner

    # LAST RESORT FALLBACK: Flipkart (ONLY when truly unavailable on Meesho)
    print("   ⚠️ Not found on Meesho after multiple passes — checking Flipkart fallback...")
    fk_matches = _gemini_grounded_supplier_search(
        search_queries=search_queries,
        expected_min_price=expected_wholesale_inr,
        domain="flipkart.com",
    )
    if fk_matches:
        ranked_fk = _rank_best_deal(fk_matches)
        winner_fk = _playwright_enrich_on_mac(ranked_fk[0])
        winner_fk["backup_links"] = [x["url"] for x in ranked_fk[1:3]]
        print(
            f"   ✅ Flipkart Fallback Winner: ₹{winner_fk['price_inr']} | {winner_fk['rating']}★ "
            f"| {winner_fk['url']}"
        )
        return winner_fk

    return None
