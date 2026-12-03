#!/usr/bin/env python3
"""
Zhoryx Pro Autonomous Dropshipping Agent (Meesho -> Smart Margin -> Shoopy)
Built for 100% iPhone control + Codemagic Apple Silicon Mac (`mac_mini_m2`).
"""

import argparse
import datetime as dt
import json
import os
import sys
from typing import Any, Dict, List

import ai_merchandiser
import category_architect
import config
import meesho_sourcer
import photo_studio
import pricing_engine
import vault_manager
from shoopy_client import ShoopyAuthError, ShoopyClient, slugify


def load_history() -> Dict[str, Any]:
    if os.path.exists(config.HISTORY_FILE):
        try:
            with open(config.HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "categories_initialized": False,
        "next_sku_num": 101,
        "added_products": [],
        "runs": [],
    }


def save_history(history: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(config.HISTORY_FILE), exist_ok=True)
    with open(config.HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def run_merchandising_cycle(
    dry_run: bool = False,
    products_count: int = config.PRODUCTS_PER_RUN,
    force_refresh_categories: bool = False,
) -> None:
    print(f"🚀 Starting Zhoryx Pro AI Dropshipping Agent ({config.STORE_URL})")
    history = load_history()
    client = ShoopyClient()

    if not dry_run:
        print("🔐 Verifying Shoopy merchant session...")
        client.verify_session()

    # 1. Organize Parent Categories + Sub-Categories + Fix Typos + Upgrade Photos + Reorder!
    force_cats = force_refresh_categories or (config.REBUILD_CATEGORIES_AND_PHOTOS == "true")
    catalog_lookup = category_architect.sync_and_rearrange_categories(
        client=client,
        force_refresh_photos=force_cats,
        already_initialized=bool(history.get("categories_initialized")),
        dry_run=dry_run,
    )
    history["categories_initialized"] = True
    save_history(history)

    # 2. Scan Live Store + Vault History so nothing is ever duplicated
    live_titles = ai_merchandiser.scrape_public_store_products()
    past_titles = [p.get("name", "") for p in history.get("added_products", [])]
    all_known_products = list(dict.fromkeys([t for t in (live_titles + past_titles) if t]))
    print(f"📦 Tracking {len(all_known_products)} existing Zhoryx products to prevent duplicates.")

    # 3. Discover Ultra-Trending Viral Indian Products via Gemini AI
    print(f"\n🔥 Discovering {products_count} ultra-trending Indian products...")
    trending_picks = ai_merchandiser.discover_ultra_trending_products(
        catalog_lookup=catalog_lookup,
        existing_products=all_known_products,
        count=products_count,
    )

    published_count = 0
    for idx, pick in enumerate(trending_picks, start=1):
        try:
            short_name = (pick.get("short_name") or pick.get("name") or "").strip()
            if not short_name:
                continue
            full_title = f"{config.STORE_NAME} {short_name}"
            print(f"\n==================================================================")
            print(f"🛍️  [{idx}/{len(trending_picks)}] Trend Pick: {full_title}")

            # 4. Hunt Meesho FIRST (Lowest Price + Highest Rating), Flipkart ONLY if absent on Meesho
            queries = pick.get("meesho_search_queries") or [short_name]
            expected_cost = int(pick.get("expected_meesho_price_inr") or 200)
            supplier_match = meesho_sourcer.find_best_supplier_product(
                search_queries=queries,
                expected_wholesale_inr=expected_cost,
            )

            if not supplier_match:
                print(f"   ⚠️ Skipping '{full_title}' — could not verify a rated listing on Meesho or Flipkart.")
                continue

            # 5. Calculate Smart Tiered Dropshipping Margin (e.g. ₹200 Meesho -> ₹349 Shoopy!)
            price_plan = pricing_engine.calculate_shoopy_pricing(supplier_match["price_inr"])
            print(
                f"   💰 Pricing Plan: {supplier_match['platform']} Cost ₹{price_plan['supplier_cost']} "
                f"({supplier_match['rating']}★) ➡️  Shoopy ₹{price_plan['sale_price']} "
                f"(MRP ₹{price_plan['mrp']} | Your Margin: +₹{price_plan['net_margin']})"
            )

            # 6. Resolve Parent Category + Sub-Category (or create dynamic Sub-Category)
            p_name = (pick.get("parent_category") or "Viral & Trending Gadgets").strip()
            s_name = (pick.get("sub_category") or "").strip()

            parent_cat = catalog_lookup["parents"].get(p_name.lower())
            if not parent_cat:
                parent_cat = next(iter(catalog_lookup["parents"].values()))

            sub_cat = catalog_lookup["subcategories"].get(s_name.lower())
            new_sub_spec = pick.get("new_sub_category_if_needed")
            if not sub_cat and isinstance(new_sub_spec, dict) and new_sub_spec.get("name"):
                sub_cat = category_architect.ensure_dynamic_subcategory(
                    client=client,
                    catalog_lookup=catalog_lookup,
                    parent_name=parent_cat["name"],
                    sub_name=new_sub_spec["name"],
                    sub_description=new_sub_spec.get("description", ""),
                    sub_image_prompt=new_sub_spec.get("image_prompt", f"Studio photo of {short_name}"),
                    dry_run=dry_run,
                )
            elif not sub_cat and parent_cat.get("subs"):
                sub_cat = parent_cat["subs"][0]

            # 7. Generate 4–5 Ultra Eye-Catching 1024x1024 Product Photos & Upload to Shoopy CDN
            print(f"   📸 Building {config.PHOTOS_PER_PRODUCT}-photo HD commercial gallery...")
            photo_bytes_list = photo_studio.build_product_photo_gallery(
                product_name=short_name,
                search_queries=queries,
                supplier_image_urls=supplier_match.get("gallery_images") or [],
                studio_prompts=pick.get("photo_prompts") or [],
                target_count=config.PHOTOS_PER_PRODUCT,
            )
            if len(photo_bytes_list) < 2:
                print(f"   ⚠️ Skipping '{full_title}' — fewer than 2 verified matching photos found.")
                continue

            cdn_urls: List[str] = []
            for p_i, img_bytes in enumerate(photo_bytes_list, start=1):
                if dry_run:
                    preview_dir = os.path.join(config.LOCAL_EXPORT_DIR, "dry_run_photos")
                    os.makedirs(preview_dir, exist_ok=True)
                    fpath = os.path.join(preview_dir, f"prod_{idx}_photo_{p_i}.jpg")
                    with open(fpath, "wb") as f:
                        f.write(img_bytes)
                    cdn_urls.append(fpath)
                else:
                    cdn_url = client.upload_image(img_bytes, filename=f"{slugify(short_name)}-{p_i}.jpg")
                    cdn_urls.append(cdn_url)
                    print(f"      ☁️  Photo {p_i}/{len(photo_bytes_list)} uploaded: {cdn_url}")

            # 8. Assign Clean Tracking SKU & Publish Live on Zhoryx!
            sku_num = int(history.get("next_sku_num") or 101)
            history["next_sku_num"] = sku_num + 1
            plat_tag = "M" if supplier_match["platform"] == "Meesho" else "F"
            sku_code = f"ZRX-{plat_tag}{sku_num:04d}"

            if dry_run:
                print(
                    f"   [DRY-RUN] Ready to publish {sku_code}: {full_title} "
                    f"in '{parent_cat['name']} -> {sub_cat['name'] if sub_cat else ''}' with {len(cdn_urls)} photos."
                )
            else:
                created_res = client.create_product(
                    short_name=short_name,
                    sku_code=sku_code,
                    sale_price=price_plan["sale_price"],
                    mrp=price_plan["mrp"],
                    image_urls=cdn_urls,
                    parent_category={"name": parent_cat["name"], "slug": parent_cat["slug"]},
                    sub_category={"name": sub_cat["name"], "slug": sub_cat["slug"]} if sub_cat else None,
                    summary=pick.get("summary", ""),
                    description_html=pick.get("description_html", ""),
                    seo_title=pick.get("seo_title", full_title),
                    seo_description=pick.get("seo_description", pick.get("summary", "")),
                    qty=config.DEFAULT_STOCK_QTY,
                    brand=config.STORE_NAME,
                )
                if isinstance(created_res, dict):
                    assigned_sku = created_res.get("prod_sku") or created_res.get("sku")
                    if assigned_sku:
                        sku_code = str(assigned_sku)
                print(f"   ✅ LIVE ON SHOOPY! SKU: {sku_code} | Price: ₹{price_plan['sale_price']}")

            # 9. Save Private Meesho/Flipkart Link + Margin Breakdown IMMEDIATELY after each product!
            ist_now = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%d %b %Y, %I:%M %p IST")
            vault_entry = {
                "sku": sku_code,
                "added_ist": ist_now,
                "shoopy_title": full_title,
                "category": parent_cat["name"],
                "sub_category": sub_cat["name"] if sub_cat else "",
                "platform": supplier_match["platform"],
                "supplier_title": supplier_match["title"],
                "supplier_url": supplier_match["url"],
                "backup_links": supplier_match.get("backup_links") or [],
                "rating": supplier_match["rating"],
                "ratings_count": supplier_match.get("ratings_count", 0),
                "supplier_cost": price_plan["supplier_cost"],
                "sale_price": price_plan["sale_price"],
                "mrp": price_plan["mrp"],
                "net_margin": price_plan["net_margin"],
                "shoopy_images": cdn_urls,
                "dry_run": dry_run,
            }
            vault_manager.record_supplier_entry(vault_entry)

            history["added_products"].append(
                {
                    "sku": sku_code,
                    "name": full_title,
                    "supplier_url": supplier_match["url"],
                    "supplier_cost": price_plan["supplier_cost"],
                    "sale_price": price_plan["sale_price"],
                    "created_at": ist_now,
                }
            )
            save_history(history)
            published_count += 1
        except ShoopyAuthError:
            raise
        except Exception as item_exc:
            print(f"   ⚠️ Skipping item #{idx} due to error (continuing batch!): {item_exc}")
            continue

    # Always make sure vault exports exist even if 0 new items were added
    vault_manager.export_iphone_vault_files(vault_manager.load_vault_entries())
    save_history(history)
    print(f"\n🎉 Run Complete! Published {published_count} viral products with private supplier links saved.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Zhoryx Codemagic Mac + iPhone Autonomous Store Agent")
    parser.add_argument("--dry-run", action="store_true", help="Test Meesho sourcing & 5-photo generation locally")
    parser.add_argument("--count", type=int, default=config.PRODUCTS_PER_RUN, help="Products to add this run")
    parser.add_argument("--refresh-categories", action="store_true", help="Force refresh all category & sub-category photos")
    parser.add_argument("--send-otp", action="store_true", help="Step 1 iPhone Login: Send Shoopy OTP to your phone")
    parser.add_argument("--verify-otp", type=str, default="", help="Step 2 iPhone Login: Verify 4-digit OTP and save token")
    parser.add_argument("--phone", type=str, default=config.MERCHANT_PHONE, help="Shoopy registered mobile number")
    args = parser.parse_args()

    try:
        if args.send_otp:
            res = ShoopyClient.request_login_otp(phone=args.phone, whatsapp=True)
            print(f"✅ OTP sent to {res['contact']}! Now run '2-iphone-verify-otp' in Codemagic with the 4-digit code.")
            return

        if args.verify_otp:
            tok = ShoopyClient.verify_login_otp(otp_code=args.verify_otp, phone=args.phone)
            has_tok = bool(tok.get("access_token"))
            print(f"✅ Shoopy Session Saved to Codemagic Mac Vault! Token active: {has_tok}")
            return

        run_merchandising_cycle(
            dry_run=args.dry_run,
            products_count=args.count,
            force_refresh_categories=args.refresh_categories,
        )
    except ShoopyAuthError as auth_err:
        print(f"\n❌ SHOOPY AUTH NEEDED: {auth_err}", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f"\n❌ AGENT ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
