"""
Zhoryx Storefront Category & Sub-Category Architect.
1. Fixes category typos (e.g. 'Accesories' -> 'Accessories').
2. Creates the full Parent Category -> Sub-Category tree (`level=0` & `level=1`).
3. Upgrades/refreshes Category & Sub-Category cover photos with eye-catching 1024x1024 studio art.
4. Rearranges ALL storefront categories (`PATCH /categories/position`) into top-converting order!
"""

from typing import Any, Dict, List, Optional

import config
import photo_studio
from shoopy_client import ShoopyClient, slugify


def sync_and_rearrange_categories(
    client: ShoopyClient,
    force_refresh_photos: bool = False,
    already_initialized: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Ensure all Parent Categories + Sub-Categories exist, have crisp eye-catching photos,
    and are arranged in optimal conversion order on https://zhoryx.store.shoopy.in/.
    Returns a lookup dictionary mapping category/sub-category names to `{name, slug, parent_slug}`.
    """
    print("\n🗂️  Checking & Organizing Storefront Categories + Sub-Categories...")
    raw_tree = [] if dry_run else client.get_categories()

    # Flatten existing parent (level 0) & child (level 1) categories properly
    existing_parents: Dict[str, Dict[str, Any]] = {}
    existing_children: Dict[str, Dict[str, Any]] = {}

    for cat in raw_tree:
        cname = (cat.get("name") or "").strip()
        is_sub = bool(cat.get("parent_cat_slug")) or int(cat.get("level") or 0) > 0
        if cname:
            if is_sub:
                existing_children[cname.lower()] = cat
            else:
                existing_parents[cname.lower()] = cat
        for child in cat.get("children") or []:
            ch_name = (child.get("name") or "").strip()
            if ch_name:
                existing_children[ch_name.lower()] = child

    ordered_parent_slugs: List[str] = []
    catalog_lookup: Dict[str, Dict[str, Any]] = {"parents": {}, "subcategories": {}}

    should_upgrade_existing_photos = force_refresh_photos or (not already_initialized)

    for bp in config.CATEGORY_BLUEPRINT:
        target_name = bp["name"]
        matched_parent: Optional[Dict[str, Any]] = existing_parents.get(target_name.lower())

        # Check legacy/typo names (e.g., 'Accesories' -> 'Accessories')
        if not matched_parent:
            for legacy in bp.get("legacy_names", []):
                if legacy.lower() in existing_parents:
                    matched_parent = existing_parents[legacy.lower()]
                    break

        if matched_parent:
            parent_slug = matched_parent.get("slug") or slugify(target_name)
            needs_rename = (matched_parent.get("name") or "").strip() != target_name
            current_thumb = str(matched_parent.get("thumbnail") or "")
            already_has_hd_cat_photo = ("cat-" in current_thumb and "1796" in current_thumb) or ("shy-pub" in current_thumb and not should_upgrade_existing_photos)
            needs_photo = force_refresh_photos or (should_upgrade_existing_photos and "cat-175" in current_thumb) or not current_thumb

            if (needs_rename or needs_photo) and not dry_run:
                try:
                    new_thumb = None
                    if needs_photo:
                        print(f"   🎨 Upgrading cover photo for Parent Category: '{target_name}'...")
                        img_b = photo_studio.generate_single_studio_photo(bp["image_prompt"], search_hint=target_name)
                        new_thumb = client.upload_image(img_b, filename=f"cat-{slugify(target_name)}.jpg")

                    if needs_rename:
                        print(f"   ✏️  Fixing category name '{matched_parent.get('name')}' -> '{target_name}'...")

                    updated = client.update_category(
                        cat_id=matched_parent["id"],
                        existing_cat=matched_parent,
                        new_name=target_name,
                        new_description=bp["description"],
                        new_thumbnail=new_thumb,
                    )
                    parent_slug = (updated or {}).get("slug") or parent_slug
                except Exception as exc:
                    print(f"   [warn] Category update skipped for '{target_name}': {exc}")
        else:
            print(f"   ✨ Creating Parent Category: '{target_name}' with eye-catching photo...")
            if dry_run:
                parent_slug = f"{slugify(target_name)}-{config.ORG_ID}"
            else:
                try:
                    img_b = photo_studio.generate_single_studio_photo(bp["image_prompt"], search_hint=target_name)
                    thumb_url = client.upload_image(img_b, filename=f"cat-{slugify(target_name)}.jpg")
                    created = client.create_category(
                        name=target_name,
                        description=bp["description"],
                        thumbnail_url=thumb_url,
                    )
                    parent_slug = (created or {}).get("slug") or slugify(target_name)
                except Exception as exc:
                    print(f"   [warn] Creating category '{target_name}' warning (retrying unique slug): {exc}")
                    try:
                        created = client.create_category(
                            name=target_name,
                            description=bp["description"],
                            thumbnail_url=thumb_url,
                            custom_slug=f"{slugify(target_name)}-{config.ORG_ID}",
                        )
                        parent_slug = (created or {}).get("slug") or f"{slugify(target_name)}-{config.ORG_ID}"
                    except Exception as exc2:
                        print(f"   [warn] Fallback category note: {exc2}")
                        parent_slug = f"{slugify(target_name)}-{config.ORG_ID}"

        ordered_parent_slugs.append(parent_slug)
        parent_info = {"name": target_name, "slug": parent_slug, "subs": []}
        catalog_lookup["parents"][target_name.lower()] = parent_info

        # Ensure all Sub-Categories exist under this Parent Category!
        for sub_bp in bp.get("subcategories", []):
            sub_name = sub_bp["name"]
            matched_sub = existing_children.get(sub_name.lower())

            if matched_sub:
                sub_slug = matched_sub.get("slug") or slugify(sub_name)
                if (force_refresh_photos or not matched_sub.get("thumbnail")) and not dry_run:
                    try:
                        print(f"      🎨 Upgrading photo for Sub-Category: '{sub_name}'...")
                        s_img = photo_studio.generate_single_studio_photo(sub_bp["image_prompt"], search_hint=sub_name)
                        s_thumb = client.upload_image(s_img, filename=f"subcat-{slugify(sub_name)}.jpg")
                        client.update_category(
                            cat_id=matched_sub["id"],
                            existing_cat=matched_sub,
                            new_name=sub_name,
                            new_description=sub_bp["description"],
                            new_thumbnail=s_thumb,
                            parent_cat_slug=parent_slug,
                        )
                    except Exception as exc:
                        print(f"      [warn] Sub-category photo update skipped for '{sub_name}': {exc}")
            else:
                print(f"      ↳ Creating Sub-Category: '{target_name}' -> '{sub_name}'...")
                if dry_run:
                    sub_slug = f"{slugify(sub_name)}-{config.ORG_ID}"
                else:
                    try:
                        s_img = photo_studio.generate_single_studio_photo(sub_bp["image_prompt"], search_hint=sub_name)
                        s_thumb = client.upload_image(s_img, filename=f"subcat-{slugify(sub_name)}.jpg")
                        created_sub = client.create_category(
                            name=sub_name,
                            description=sub_bp["description"],
                            thumbnail_url=s_thumb,
                            parent_cat_slug=parent_slug,
                        )
                        sub_slug = (created_sub or {}).get("slug") or slugify(sub_name)
                    except Exception as exc:
                        print(f"      [warn] Sub-category '{sub_name}' note (retrying unique slug): {exc}")
                        try:
                            created_sub = client.create_category(
                                name=sub_name,
                                description=sub_bp["description"],
                                thumbnail_url=s_thumb,
                                parent_cat_slug=parent_slug,
                                custom_slug=f"{slugify(sub_name)}-{config.ORG_ID}",
                            )
                            sub_slug = (created_sub or {}).get("slug") or f"{slugify(sub_name)}-{config.ORG_ID}"
                        except Exception:
                            sub_slug = parent_slug

            sub_entry = {
                "name": sub_name,
                "slug": sub_slug,
                "parent_name": target_name,
                "parent_slug": parent_slug,
            }
            parent_info["subs"].append(sub_entry)
            catalog_lookup["subcategories"][sub_name.lower()] = sub_entry

    # Keep any extra user-created top-level categories at the end so nothing gets lost
    for cat in raw_tree:
        is_sub = bool(cat.get("parent_cat_slug")) or int(cat.get("level") or 0) > 0
        s = cat.get("slug")
        if s and not is_sub and s not in ordered_parent_slugs:
            ordered_parent_slugs.append(s)

    if not dry_run and ordered_parent_slugs:
        print(f"   🔀 Rearranging storefront categories order: {ordered_parent_slugs}")
        client.reorder_categories(ordered_parent_slugs)

    return catalog_lookup


def ensure_dynamic_subcategory(
    client: ShoopyClient,
    catalog_lookup: Dict[str, Any],
    parent_name: str,
    sub_name: str,
    sub_description: str,
    sub_image_prompt: str,
    dry_run: bool = False,
) -> Dict[str, str]:
    """Allow the AI to spin up a brand-new Sub-Category on the fly when a new viral micro-niche appears."""
    sub_key = sub_name.strip().lower()
    if sub_key in catalog_lookup["subcategories"]:
        return catalog_lookup["subcategories"][sub_key]

    parent_obj = catalog_lookup["parents"].get(parent_name.strip().lower())
    if not parent_obj:
        parent_obj = next(iter(catalog_lookup["parents"].values()))

    print(f"   ✨ Creating New Trend Sub-Category: '{parent_obj['name']}' -> '{sub_name}'...")
    if dry_run:
        new_slug = f"{slugify(sub_name)}-{config.ORG_ID}"
    else:
        img_b = photo_studio.generate_single_studio_photo(sub_image_prompt)
        thumb_url = client.upload_image(img_b, filename=f"subcat-{slugify(sub_name)}.jpg")
        created = client.create_category(
            name=sub_name,
            description=sub_description,
            thumbnail_url=thumb_url,
            parent_cat_slug=parent_obj["slug"],
        )
        new_slug = (created or {}).get("slug") or slugify(sub_name)

    entry = {
        "name": sub_name,
        "slug": new_slug,
        "parent_name": parent_obj["name"],
        "parent_slug": parent_obj["slug"],
    }
    catalog_lookup["subcategories"][sub_key] = entry
    return entry
