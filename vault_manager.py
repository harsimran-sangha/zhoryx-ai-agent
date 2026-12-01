"""
Zhoryx Private Supplier Vault Manager (100% Private — Never Visible to Store Customers!).
Saves every Meesho / Flipkart supplier link, exact wholesale cost, Shoopy selling price,
your ₹ profit margin, ★ rating, and SKU into 3 iPhone-friendly private files:
  1. `private_vault/SUPPLIER_DASHBOARD.html` -> Interactive dark-mode iPhone web card view (in Codemagic Artifacts!)
  2. `private_vault/SUPPLIER_LINKS.md`       -> Clean Markdown table (synced to your Private GitHub Repo)
  3. `private_vault/supplier_vault.csv`      -> Opens directly in iPhone Files / Apple Numbers
"""

import csv
import datetime as dt
import html
import json
import os
from typing import Any, Dict, List

import config


def load_vault_entries() -> List[Dict[str, Any]]:
    if os.path.exists(config.SUPPLIER_JSON_FILE):
        try:
            with open(config.SUPPLIER_JSON_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []


def record_supplier_entry(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries = load_vault_entries()
    entries.insert(0, entry)  # Newest at the top for quick access on iPhone!

    os.makedirs(os.path.dirname(config.SUPPLIER_JSON_FILE), exist_ok=True)
    with open(config.SUPPLIER_JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)

    export_iphone_vault_files(entries)
    return entries


def export_iphone_vault_files(entries: List[Dict[str, Any]]) -> None:
    os.makedirs(config.LOCAL_EXPORT_DIR, exist_ok=True)

    # 1. Export CSV (opens natively in iPhone Files / Numbers)
    csv_path = os.path.join(config.LOCAL_EXPORT_DIR, "supplier_vault.csv")
    fieldnames = [
        "sku",
        "added_ist",
        "shoopy_title",
        "category",
        "sub_category",
        "platform",
        "supplier_cost_inr",
        "shoopy_sale_price_inr",
        "your_profit_margin_inr",
        "shoopy_mrp_inr",
        "supplier_rating",
        "supplier_url",
        "backup_url_1",
        "shoopy_image",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as cf:
        writer = csv.DictWriter(cf, fieldnames=fieldnames)
        writer.writeheader()
        for e in entries:
            backups = e.get("backup_links") or []
            writer.writerow(
                {
                    "sku": e.get("sku", ""),
                    "added_ist": e.get("added_ist", ""),
                    "shoopy_title": e.get("shoopy_title", ""),
                    "category": e.get("category", ""),
                    "sub_category": e.get("sub_category", ""),
                    "platform": e.get("platform", "Meesho"),
                    "supplier_cost_inr": e.get("supplier_cost", 0),
                    "shoopy_sale_price_inr": e.get("sale_price", 0),
                    "your_profit_margin_inr": e.get("net_margin", 0),
                    "shoopy_mrp_inr": e.get("mrp", 0),
                    "supplier_rating": f"{e.get('rating', 4.0)}★",
                    "supplier_url": e.get("supplier_url", ""),
                    "backup_url_1": backups[0] if backups else "",
                    "shoopy_image": (e.get("shoopy_images") or [""])[0],
                }
            )

    # 2. Export Markdown Table (for Private GitHub Repo viewing on iPhone)
    md_path = os.path.join(config.LOCAL_EXPORT_DIR, "SUPPLIER_LINKS.md")
    lines = [
        "# 🔒 Zhoryx Private Meesho / Flipkart Supplier Vault",
        f"_Last Updated: {dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')} · Total Products: **{len(entries)}**_",
        "",
        "> **How to fulfill an order on iPhone:** Check the product `SKU` on your Shoopy Order screen, tap its **Open Supplier Link** below (opens directly in your Meesho/Flipkart iPhone app), and ship to your customer's address!",
        "",
        "| SKU | Shoopy Product | Category → Sub-Category | Supplier Cost | Shoopy Price | **Your Margin** | Rating | Direct Link |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
    ]
    for e in entries:
        url = e.get("supplier_url", "#")
        plat = e.get("platform", "Meesho")
        lines.append(
            f"| `{e.get('sku','')}` | **{e.get('shoopy_title','')}** | "
            f"{e.get('category','')} → {e.get('sub_category','')} | "
            f"₹{e.get('supplier_cost',0)} | ₹{e.get('sale_price',0)} | "
            f"**+₹{e.get('net_margin',0)}** | {e.get('rating',4.0)}★ | "
            f"[👉 Open on {plat}]({url}) |"
        )
    with open(md_path, "w", encoding="utf-8") as mf:
        mf.write("\n".join(lines) + "\n")

    # 3. Export Interactive iPhone Safari Dashboard (`SUPPLIER_DASHBOARD.html`)
    html_path = os.path.join(config.LOCAL_EXPORT_DIR, "SUPPLIER_DASHBOARD.html")
    cards_html = []
    for e in entries:
        thumb = html.escape((e.get("shoopy_images") or [""])[0])
        title = html.escape(e.get("shoopy_title", ""))
        sku = html.escape(e.get("sku", ""))
        cat_path = html.escape(f"{e.get('category', '')} › {e.get('sub_category', '')}")
        plat = html.escape(e.get("platform", "Meesho"))
        s_url = html.escape(e.get("supplier_url", "#"))
        backups = e.get("backup_links") or []
        backup_btn = (
            f'<a class="btn-sub" href="{html.escape(backups[0])}" target="_blank" rel="noopener">Backup Seller ↗</a>'
            if backups
            else ""
        )
        badge_cls = "badge-meesho" if plat.lower() == "meesho" else "badge-fk"

        cards_html.append(
            f"""
            <div class="card" data-search="{title.lower()} {sku.lower()} {cat_path.lower()}">
              <div class="card-top">
                <img src="{thumb}" alt="" loading="lazy" />
                <div class="meta">
                  <div class="badges">
                    <span class="sku">{sku}</span>
                    <span class="{badge_cls}">{plat} · {e.get('rating', 4.0)}★</span>
                  </div>
                  <h3>{title}</h3>
                  <p class="cat">{cat_path}</p>
                </div>
              </div>
              <div class="price-grid">
                <div><span>{plat} Cost</span><strong>₹{e.get('supplier_cost', 0)}</strong></div>
                <div><span>Shoopy Price</span><strong>₹{e.get('sale_price', 0)}</strong></div>
                <div class="profit"><span>Your Margin</span><strong>+₹{e.get('net_margin', 0)}</strong></div>
              </div>
              <div class="actions">
                <a class="btn-main" href="{s_url}" target="_blank" rel="noopener">🛍️ Buy on {plat} (₹{e.get('supplier_cost', 0)}) ↗</a>
                {backup_btn}
              </div>
            </div>
            """
        )

    dashboard_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1" />
<title>Zhoryx Private Supplier Vault</title>
<style>
  :root {{ --bg:#0b0f19; --card:#151c2c; --line:#243049; --txt:#f3f6fc; --muted:#93a3c0; --green:#22c55e; --pink:#f43f5e; --blue:#3b82f6; }}
  * {{ box-sizing:border-box; font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text",sans-serif; }}
  body {{ margin:0; padding:16px; background:var(--bg); color:var(--txt); }}
  header {{ max-width:640px; margin:0 auto 16px; }}
  h1 {{ font-size:20px; margin:0 0 4px; }}
  .sub {{ color:var(--muted); font-size:13px; margin:0 0 12px; }}
  input {{ width:100%; padding:12px 14px; border-radius:12px; border:1px solid var(--line); background:var(--card); color:var(--txt); font-size:15px; outline:none; }}
  .list {{ max-width:640px; margin:0 auto; display:flex; flex-direction:column; gap:12px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:14px; }}
  .card-top {{ display:flex; gap:12px; align-items:center; }}
  .card-top img {{ width:74px; height:74px; border-radius:12px; object-fit:cover; background:#000; flex-shrink:0; }}
  .badges {{ display:flex; gap:6px; flex-wrap:wrap; margin-bottom:4px; }}
  .sku {{ background:#1e293b; color:#cbd5e1; font-size:11px; font-weight:700; padding:3px 7px; border-radius:6px; }}
  .badge-meesho {{ background:rgba(244,63,94,0.18); color:#fda4af; font-size:11px; font-weight:700; padding:3px 7px; border-radius:6px; }}
  .badge-fk {{ background:rgba(59,130,246,0.2); color:#93c5fd; font-size:11px; font-weight:700; padding:3px 7px; border-radius:6px; }}
  h3 {{ font-size:15px; margin:2px 0 4px; line-height:1.3; }}
  .cat {{ font-size:12px; color:var(--muted); margin:0; }}
  .price-grid {{ display:grid; grid-template-columns:1fr 1fr 1fr; gap:8px; margin:12px 0; background:#0f1523; padding:10px; border-radius:12px; text-align:center; }}
  .price-grid span {{ display:block; font-size:11px; color:var(--muted); margin-bottom:2px; }}
  .price-grid strong {{ font-size:15px; }}
  .profit strong {{ color:var(--green); }}
  .actions {{ display:flex; gap:8px; }}
  .btn-main {{ flex:1; text-align:center; background:linear-gradient(135deg,#e11d48,#be123c); color:#fff; text-decoration:none; font-weight:700; font-size:14px; padding:11px; border-radius:11px; }}
  .btn-sub {{ background:#1e293b; color:#e2e8f0; text-decoration:none; font-size:13px; font-weight:600; padding:11px 12px; border-radius:11px; }}
</style>
</head>
<body>
  <header>
    <h1>🔒 Zhoryx Private Supplier Vault ({len(entries)})</h1>
    <p class="sub">Private Meesho &amp; Flipkart links + margins. Search by SKU or Product Name when an order arrives!</p>
    <input id="q" type="search" placeholder="🔎 Search SKU (e.g. ZRX-0001) or product name..." oninput="filterCards(this.value)" />
  </header>
  <div class="list" id="cards">
    {''.join(cards_html)}
  </div>
  <script>
    function filterCards(val) {{
      const q = val.toLowerCase().trim();
      document.querySelectorAll('.card').forEach(c => {{
        c.style.display = (!q || c.dataset.search.includes(q)) ? '' : 'none';
      }});
    }}
  </script>
</body>
</html>"""
    with open(html_path, "w", encoding="utf-8") as hf:
        hf.write(dashboard_doc)
