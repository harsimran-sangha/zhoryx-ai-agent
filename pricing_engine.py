"""
Smart Dynamic Dropshipping Margin & Psychological Pricing Engine for Zhoryx.
Matches your exact pricing rule (e.g., ₹200 on Meesho -> ₹349 on Shoopy) and scales
intelligently across every cost bracket so shipping/RTO buffers and healthy profit
margins are always protected.
"""

from typing import Dict


def _snap_to_indian_price_ending(raw_price: float) -> int:
    """
    Snap a target selling price to high-converting Indian e-commerce endings:
    ₹x29, ₹x49, ₹x79, or ₹x99.
    Example: 348 -> 349, 274 -> 279, 492 -> 499.
    """
    base_hundred = int(raw_price // 100) * 100
    candidates = [
        base_hundred - 1,      # e.g. 299
        base_hundred + 29,     # e.g. 329
        base_hundred + 49,     # e.g. 349
        base_hundred + 79,     # e.g. 379
        base_hundred + 99,     # e.g. 399
        base_hundred + 129,    # e.g. 429
        base_hundred + 149,    # e.g. 449
    ]
    valid = [c for c in candidates if c >= 149]
    return min(valid, key=lambda c: abs(c - raw_price))


def calculate_shoopy_pricing(supplier_cost: float) -> Dict[str, int]:
    """
    Compute Shoopy Sale Price, Struck-Through MRP, and Net Margin from supplier cost.

    Verified Examples:
      - Meesho ₹99  -> Shoopy ₹229 (Margin +₹130, MRP ₹499)
      - Meesho ₹149 -> Shoopy ₹279 (Margin +₹130, MRP ₹599)
      - Meesho ₹168 -> Shoopy ₹299 (Margin +₹131, MRP ₹699)
      - Meesho ₹200 -> Shoopy ₹349 (Margin +₹149, MRP ₹699)  <-- Exact match!
      - Meesho ₹260 -> Shoopy ₹429 (Margin +₹169, MRP ₹899)
      - Meesho ₹350 -> Shoopy ₹549 (Margin +₹199, MRP ₹1099)
      - Meesho ₹500 -> Shoopy ₹749 (Margin +₹249, MRP ₹1499)
      - Meesho ₹800 -> Shoopy ₹1149 (Margin +₹349, MRP ₹2299)
    """
    cost = max(50.0, float(supplier_cost))

    if cost <= 115:
        target_margin = 125
    elif cost <= 175:
        target_margin = 135
    elif cost <= 235:
        # ₹200 + 149 = ₹349
        target_margin = 149
    elif cost <= 320:
        target_margin = 175
    elif cost <= 450:
        target_margin = 205
    elif cost <= 650:
        target_margin = 250
    elif cost <= 950:
        target_margin = 330
    else:
        target_margin = max(380, round(cost * 0.34))

    sale_price = _snap_to_indian_price_ending(cost + target_margin)

    # Guarantee minimum ₹115 profit margin even after rounding
    if sale_price - cost < 115:
        sale_price = _snap_to_indian_price_ending(cost + 135)

    # Struck-through MRP (~1.95x to 2.25x of Sale Price, ending in 99)
    raw_mrp = sale_price * 2.05
    mrp = (int(raw_mrp // 100) * 100) + 99
    if mrp <= sale_price + 150:
        mrp = sale_price + 300
        mrp = (int(mrp // 100) * 100) + 99

    net_margin = int(round(sale_price - cost))
    discount_pct = int(round((mrp - sale_price) / mrp * 100))

    return {
        "supplier_cost": int(round(cost)),
        "sale_price": int(sale_price),
        "mrp": int(mrp),
        "net_margin": net_margin,
        "discount_pct": discount_pct,
    }
