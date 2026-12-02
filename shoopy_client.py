import json
import os
import re
import time
from typing import Any, Dict, List, Optional
import requests

import config


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:70] or f"item-{int(time.time())}"


class ShoopyAuthError(RuntimeError):
    """Raised when SHOOPY_ACCESS_TOKEN is missing or expired (HTTP 401)."""


def load_saved_token() -> str:
    """Load SHOOPY_ACCESS_TOKEN from env var first, or fallback to Codemagic OTP vault."""
    if config.SHOOPY_ACCESS_TOKEN:
        return config.SHOOPY_ACCESS_TOKEN
    if os.path.exists(config.AUTH_FILE):
        try:
            with open(config.AUTH_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                tok = (data.get("access_token") or "").strip()
                if tok:
                    return tok
        except Exception:
            pass
    return ""


def save_token_to_vault(token_payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(config.AUTH_FILE), exist_ok=True)
    with open(config.AUTH_FILE, "w", encoding="utf-8") as f:
        json.dump(token_payload, f, indent=2)


class ShoopyClient:
    """Full Merchant REST Client for Shoopy (ia.api.shoopy.in)."""

    def __init__(
        self,
        access_token: Optional[str] = None,
        store_id: int = config.STORE_ID,
        org_id: int = config.ORG_ID,
    ):
        self.access_token = (access_token or load_saved_token()).strip()
        self.store_id = store_id
        self.org_id = org_id
        self.base_url = config.SHOOPY_API_BASE
        self.session = requests.Session()
        self.session.headers.update(
            {
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "application/json",
                "Origin": "https://web.shoopy.in",
                "Referer": "https://web.shoopy.in/",
                "User-Agent": (
                    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1"
                ),
            }
        )
        if self.access_token:
            self.session.headers["Authorization"] = f"Bearer {self.access_token}"

    # ------------------------------------------------------------------
    # iPhone Zero-PC OTP Authentication Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def request_login_otp(phone: str = config.MERCHANT_PHONE, whatsapp: bool = True) -> Dict[str, Any]:
        """Send a 4-digit Shoopy login OTP directly to your iPhone SMS / WhatsApp."""
        digits = re.sub(r"\D", "", phone)
        if len(digits) == 10:
            contact = f"+91{digits}"
        elif not phone.startswith("+"):
            contact = f"+{digits}"
        else:
            contact = phone

        url = f"{config.SHOOPY_API_BASE}/api/v1/auth/oauth/v2/otp?slug="
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Content-Type": "application/json",
            "Authorization": "Bearer 9028aa05-508c-4ee7-bb8d-5224c0f31c11",
            "Origin": "https://web.shoopy.in",
            "Referer": "https://web.shoopy.in/login",
        }
        body = {
            "mobile": contact,
            "channel": "whatsapp" if whatsapp else "sms",
        }
        resp = requests.post(url, json=body, headers=headers, timeout=25)
        if not resp.ok:
            # Try fallback SMS payload format
            body_sms = {"mobile": contact, "channel": "sms"}
            resp = requests.post(url, json=body_sms, headers=headers, timeout=25)
        if not resp.ok:
            raise RuntimeError(f"OTP Request failed ({resp.status_code}): {resp.text[:300]}")
        return {"contact": contact, "response": resp.json()}

    @staticmethod
    def verify_login_otp(otp_code: str, phone: str = config.MERCHANT_PHONE) -> Dict[str, Any]:
        """Exchange the 4-digit OTP for a Shoopy Bearer access_token and save to Codemagic vault."""
        digits = re.sub(r"\D", "", phone)
        contact = f"+91{digits}" if len(digits) == 10 else (phone if phone.startswith("+") else f"+{digits}")
        code = re.sub(r"\D", "", str(otp_code))[:6]

        url = f"{config.SHOOPY_API_BASE}/api/v1/auth/oauth/token"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Requested-With": "XMLHttpRequest",
            "Authorization": "Basic b25hcHByLWJhY2tlbmQ6b25hcHByLWJhY2tlbmQtQnVLcVB4bURCM1ZSbg==",
            "Origin": "https://web.shoopy.in",
        }
        form_data = f"grant_type=password&username={requests.utils.quote(contact)}&password={code}"
        resp = requests.post(url, data=form_data, headers=headers, timeout=25)
        if not resp.ok:
            raise RuntimeError(f"OTP Verification failed ({resp.status_code}): {resp.text[:300]}")
        token_data = resp.json()
        save_token_to_vault(token_data)
        return token_data

    # ------------------------------------------------------------------
    # Core API Helpers
    # ------------------------------------------------------------------
    def _check_response(self, resp: requests.Response, action: str) -> Any:
        if resp.status_code == 401:
            raise ShoopyAuthError(
                f"[{action}] Shoopy returned 401 Unauthorized. "
                "Your Shoopy login session expired. Run the '1-send-shoopy-otp' & '2-save-shoopy-otp' "
                "workflows in Codemagic on your iPhone (or update SHOOPY_ACCESS_TOKEN)."
            )
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:500]}

        if not resp.ok:
            msg = data.get("message") if isinstance(data, dict) else str(data)
            raise RuntimeError(f"[{action}] HTTP {resp.status_code}: {msg}")
        return data

    def verify_session(self) -> Dict[str, Any]:
        if not self.access_token:
            raise ShoopyAuthError(
                "No Shoopy token found! Set SHOOPY_ACCESS_TOKEN in Codemagic Environment Variables "
                "OR run the 2-tap OTP workflow from your iPhone."
            )
        resp = self.session.get(f"{self.base_url}/api/v1/customer/logged-in", timeout=25)
        return self._check_response(resp, "verify_session")

    def upload_image(self, image_bytes: bytes, filename: str = "photo.jpg") -> str:
        """Upload 1024x1024 JPEG to Shoopy's Google Cloud CDN (shy-pub/{org_id})."""
        stem, dot, ext = filename.rpartition(".")
        if not dot:
            stem, ext = filename, "jpg"
        unique_name = f"{slugify(stem)}-{int(time.time() * 1000)}.{ext}"
        url = (
            f"{self.base_url}:443/api/v1/cloud/file/pub"
            f"?cloud-file-name={unique_name}&cloud-file-loc={self.org_id}"
        )
        files = {"file": (unique_name, image_bytes, "image/jpeg")}
        resp = self.session.post(url, files=files, timeout=50)
        data = self._check_response(resp, "upload_image")
        location = (data.get("payload") or {}).get("location") or data.get("location")
        if not location:
            raise RuntimeError(f"[upload_image] Missing CDN location in response: {data}")
        return location

    # ------------------------------------------------------------------
    # Categories, Sub-Categories, Photo Updates & Storefront Reordering
    # ------------------------------------------------------------------
    def get_categories(self) -> List[Dict[str, Any]]:
        """Return full category tree (level 0 parents with `children` sub-categories)."""
        url = f"{self.base_url}/api/v3/store/{self.store_id}/categories"
        resp = self.session.get(url, timeout=25)
        data = self._check_response(resp, "get_categories")
        payload = data.get("payload") if isinstance(data, dict) else data
        return payload if isinstance(payload, list) else []

    def create_category(
        self,
        name: str,
        description: str,
        thumbnail_url: Optional[str],
        parent_cat_slug: Optional[str] = None,
        custom_slug: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create either a Parent Category (level=0) or Sub-Category (level=1)."""
        cat_slug = custom_slug or slugify(name)
        body = {
            "name": name.strip()[:60],
            "description": (description or "").strip()[:500] or None,
            "level": 1 if parent_cat_slug else 0,
            "is_leaf_node": bool(parent_cat_slug),
            "parent_cat_slug": parent_cat_slug or None,
            "thumbnail": thumbnail_url,
            "google_category": None,
            "slug": cat_slug,
            "seo_title": f"Buy {name} Online in India | {config.STORE_NAME}"[:70],
            "seo_description": (description or f"Shop trending {name} at {config.STORE_NAME} India.")[:160],
            "product_sorting": "DEFAULT",
            "allow_redirect": False,
        }
        url = f"{self.base_url}/api/v3/store/{self.store_id}/categories"
        resp = self.session.post(url, json=body, timeout=30)
        data = self._check_response(resp, f"create_category:{name}")
        return data.get("payload") if isinstance(data, dict) and "payload" in data else data

    def update_category(
        self,
        cat_id: Any,
        existing_cat: Dict[str, Any],
        new_name: Optional[str] = None,
        new_description: Optional[str] = None,
        new_thumbnail: Optional[str] = None,
        parent_cat_slug: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update an existing category (fixes typos like 'Accesories' & upgrades thumbnails)."""
        name = (new_name or existing_cat.get("name") or "").strip()[:60]
        desc = (new_description or existing_cat.get("description") or "").strip()[:500] or None
        parent = parent_cat_slug if parent_cat_slug is not None else existing_cat.get("parent_cat_slug")
        slug_val = existing_cat.get("slug") or slugify(name)
        body = {
            "id": cat_id,
            "name": name,
            "description": desc,
            "level": 1 if parent else int(existing_cat.get("level") or 0),
            "is_leaf_node": bool(parent),
            "parent_cat_slug": parent or None,
            "thumbnail": new_thumbnail or existing_cat.get("thumbnail"),
            "google_category": existing_cat.get("google_category"),
            "slug": slug_val,
            "seo_title": f"Buy {name} Online | {config.STORE_NAME}"[:70],
            "seo_description": (desc or f"Shop {name} at {config.STORE_NAME}.")[:160],
            "product_sorting": existing_cat.get("product_sorting") or "DEFAULT",
            "allow_redirect": True,
        }
        url = f"{self.base_url}/api/v3/store/{self.store_id}/categories/{cat_id}"
        resp = self.session.patch(url, json=body, timeout=30)
        data = self._check_response(resp, f"update_category:{name}")
        return data.get("payload") if isinstance(data, dict) and "payload" in data else data

    def reorder_categories(self, ordered_slugs: List[str]) -> None:
        """
        Rearrange storefront categories from #1 to #N.
        Shoopy's /categories/position expects {slug: descending_weight} where highest weight = first.
        """
        clean_slugs = [s for s in ordered_slugs if s]
        if not clean_slugs:
            return
        total = len(clean_slugs)
        position_map = {slug: (total - idx) for idx, slug in enumerate(clean_slugs)}
        url = f"{self.base_url}/api/v3/store/{self.store_id}/categories/position"
        resp = self.session.patch(url, json=position_map, timeout=25)
        self._check_response(resp, "reorder_categories")

    # ------------------------------------------------------------------
    # Product Publishing (Parent Category + Sub-Category + 4-5 Photos + SKU)
    # ------------------------------------------------------------------
    def create_product(
        self,
        short_name: str,
        sku_code: str,
        sale_price: int,
        mrp: int,
        image_urls: List[str],
        parent_category: Dict[str, str],
        sub_category: Optional[Dict[str, str]],
        summary: str,
        description_html: str,
        seo_title: str,
        seo_description: str,
        qty: int = config.DEFAULT_STOCK_QTY,
        brand: str = config.STORE_NAME,
    ) -> Dict[str, Any]:
        """Publish a live product mapped to BOTH Parent Category and Sub-Category."""
        clean_short = short_name.strip()
        if clean_short.lower().startswith(brand.lower()):
            clean_short = clean_short[len(brand):].strip(" -–:")
        display_name = f"{brand} {clean_short}"

        categories_list = [
            {
                "cat_name": parent_category["name"],
                "cat_slug": parent_category["slug"],
                "position": 0,
            }
        ]
        primary_cat = parent_category
        if sub_category and sub_category.get("slug") and sub_category["slug"] != parent_category["slug"]:
            categories_list.append(
                {
                    "cat_name": sub_category["name"],
                    "cat_slug": sub_category["slug"],
                    "position": 1,
                }
            )
            primary_cat = sub_category

        product_obj = {
            "name": clean_short,
            "display_name": display_name,
            "sku": sku_code,
            "brand": brand,
            "sale_price": float(sale_price),
            "mrp": float(max(mrp, sale_price)),
            "purchase_price": None,
            "images": image_urls,
            "show_online": True,
            "measuring_unit": "pcs",
            "summary": summary[:300] if summary else None,
            "description": description_html,
            "sp_tax_included": True,
            "pp_tax_included": False,
            "tax_group": None,
            "qty": int(qty),
            "min_qty": 0,
            "max_qty": 0,
            "barcode": None,
            "hsn_code": None,
            "categories": categories_list,
            "cat_slug": primary_cat["slug"],
            "cat_name": primary_cat["name"],
            "seo_title": (seo_title or display_name)[:70],
            "seo_description": (seo_description or summary)[:160],
            "attributes": [],
            "extra_product_fields": [],
            "weight": 0.28,
            "length": 14,
            "width": 11,
            "height": 7,
            "video_url": None,
            "payment_mode": None,
        }

        payload = {
            "product_images": image_urls,
            "product": product_obj,
            "variations": [],
        }

        url = f"{self.base_url}/api/v2/business/store/{self.store_id}/product/variations"
        resp = self.session.post(url, json=payload, timeout=45)
        if not resp.ok and resp.status_code != 401:
            # Retry without custom `sku` in case Shoopy prefers auto-assigning SKU-XXXX on new creates
            product_no_sku = {k: v for k, v in product_obj.items() if k != "sku"}
            payload_no_sku = {"product_images": image_urls, "product": product_no_sku, "variations": []}
            resp = self.session.post(url, json=payload_no_sku, timeout=45)
        if not resp.ok and resp.status_code != 401:
            fallback_url = f"{self.base_url}/api/v2/business/store/{self.store_id}/product"
            product_no_sku = {k: v for k, v in product_obj.items() if k != "sku"}
            resp = self.session.post(fallback_url, json=product_no_sku, timeout=45)

        data = self._check_response(resp, f"create_product:{display_name}")
        return data.get("payload") if isinstance(data, dict) and "payload" in data else data
