import os

# ============================================================================
# ZHORYX STORE SETTINGS (Pre-configured for https://zhoryx.store.shoopy.in/)
# ============================================================================
STORE_NAME = "Zhoryx"
STORE_SLUG = "zhoryx"
STORE_URL = "https://zhoryx.store.shoopy.in"
STORE_ID = int(os.getenv("SHOOPY_STORE_ID", "468355"))
ORG_ID = int(os.getenv("SHOOPY_ORG_ID", "463061"))
MERCHANT_PHONE = os.getenv("SHOOPY_PHONE", "7589165013")

SHOOPY_API_BASE = "https://ia.api.shoopy.in"

# Secrets (set in Codemagic 'zhoryx_secrets' Environment Group on your iPhone)
SHOOPY_ACCESS_TOKEN = os.getenv("SHOOPY_ACCESS_TOKEN", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# Run Configuration
PRODUCTS_PER_RUN = int(os.getenv("PRODUCTS_PER_RUN", "10"))
PHOTOS_PER_PRODUCT = int(os.getenv("PHOTOS_PER_PRODUCT", "5"))  # 4-5 eye-catching photos per product
DEFAULT_STOCK_QTY = int(os.getenv("DEFAULT_STOCK_QTY", "200"))
REBUILD_CATEGORIES_AND_PHOTOS = os.getenv("REBUILD_CATEGORIES", "auto").strip().lower()

# Persistent storage paths (persisted across Codemagic Mac builds + synced to Private GitHub Repo)
VAULT_DIR = os.path.expanduser(os.getenv("ZHORYX_VAULT_DIR", "~/.zhoryx_vault"))
LOCAL_EXPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "private_vault")

AUTH_FILE = os.path.join(VAULT_DIR, "shoopy_auth.json")
HISTORY_FILE = os.path.join(VAULT_DIR, "catalog_history.json")
SUPPLIER_JSON_FILE = os.path.join(VAULT_DIR, "supplier_vault.json")

# ============================================================================
# MASTER CATEGORY -> SUB-CATEGORY HIERARCHY & DISPLAY PRIORITY (TOP TO BOTTOM)
# ============================================================================
# Ordered from #1 Most Eye-Catching / Highest Converting to #5
CATEGORY_BLUEPRINT = [
    {
        "name": "Viral & Trending Gadgets",
        "legacy_names": ["Viral & Trending Finds", "Trending Gadgets"],
        "description": "India's hottest viral Instagram Reels & daily problem-solving gadgets by Zhoryx.",
        "image_prompt": "Ultra eye-catching luxury e-commerce studio display of futuristic viral smart gadgets, glowing levitating lamp, sleek wireless pocket tech on dark slate studio podium with neon cyan and warm gold rim lighting, 8k commercial photography, no text",
        "subcategories": [
            {
                "name": "Viral Reels Finds",
                "description": "Trending viral gadgets everyone is talking about.",
                "image_prompt": "Sleek viral pocket thermal mini printer, glowing RGB desk gadget and smart pocket tech arranged on clean minimalist studio podium, vibrant commercial lighting, 8k product photo, no text",
            },
            {
                "name": "Daily Problem Solvers",
                "description": "Clever everyday home, travel & personal utility gadgets.",
                "image_prompt": "Modern electric fabric lint remover, mini portable sealing gadget and ultrasonic cleaner on bright clean studio surface, crisp commercial product photography, no text",
            },
            {
                "name": "Mini Portable Appliances",
                "description": "Rechargeable portable blenders, mini fans & personal gadgets.",
                "image_prompt": "Sleek rechargeable USB portable smoothie blender bottle with fresh vibrant fruit splash aesthetic on clean white marble studio counter, commercial photography, no text",
            },
        ],
    },
    {
        "name": "Watches",
        "legacy_names": ["Watches & Wearables"],
        "description": "Luxury magnetic chain watches, men's chronographs & smart wearables.",
        "image_prompt": "Luxury rose-gold women's magnetic starry sky watch and sleek matte-black men's chronograph watch displayed on velvet and marble studio pedestal, dramatic jewelry lighting, 8k macro product photo, no text",
        "subcategories": [
            {
                "name": "Women's Luxury & Magnetic Watches",
                "description": "Trending magnetic mesh, rose-gold & bracelet watches for women.",
                "image_prompt": "Elegant rose-gold magnetic mesh strap women's watch with diamond-cut dial on cream silk jewelry cushion, soft golden hour studio lighting, macro luxury photography, no text",
            },
            {
                "name": "Men's Fashion & Sport Watches",
                "description": "Bold analog, stainless steel & waterproof sport watches for men.",
                "image_prompt": "Premium matte black and silver stainless steel men's luxury analog watch on dark stone pedestal, crisp rim lighting, commercial watch photography, no text",
            },
            {
                "name": "Smartwatches & Fitness Bands",
                "description": "AMOLED calling smartwatches & health trackers.",
                "image_prompt": "Sleek bezel-less curved AMOLED smartwatch with metallic strap glowing vibrant watchface floating slightly over clean studio podium, 8k tech commercial photo, no text",
            },
        ],
    },
    {
        "name": "Electronic Products",
        "legacy_names": ["Electronics"],
        "description": "High-speed GaN chargers, ANC wireless earbuds, creator ring lights & smart electronics.",
        "image_prompt": "Premium matte black TWS wireless earbuds in open glowing case, compact GaN fast charger and RGB studio light on sleek minimalist tech podium, crisp studio lighting, no text",
        "subcategories": [
            {
                "name": "TWS Earbuds & Bluetooth Audio",
                "description": "Deep-bass wireless earbuds, gaming TWS & portable speakers.",
                "image_prompt": "Sleek matte black ANC true wireless earbuds with subtle LED indicator charging case next to compact metallic Bluetooth speaker on clean studio surface, 8k commercial shot, no text",
            },
            {
                "name": "Fast Chargers & Power Banks",
                "description": "Ultra-fast Type-C chargers, MagSafe power banks & multi-cables.",
                "image_prompt": "Compact magnetic wireless power bank and 65W Type-C fast charger with braided cable neatly coiled on minimalist light grey tech podium, studio lighting, no text",
            },
            {
                "name": "Creator Lights & Wireless Mics",
                "description": "LED ring lights, collar wireless mics & vlogging tripods.",
                "image_prompt": "Clip-on dual wireless lapel microphone with charging case and glowing desktop LED ring light on modern creator studio desk, commercial photography, no text",
            },
        ],
    },
    {
        "name": "Home Decor Products",
        "legacy_names": ["Home Decor"],
        "description": "3D galaxy crystal lamps, rose diamond touch lights, sunset projectors & aesthetic room decor.",
        "image_prompt": "Glowing 3D galaxy crystal ball lamp on warm wooden base beside a sparkling diamond-cut rose touch table lamp in cozy luxury bedroom setting, warm bokeh lighting, 8k photo, no text",
        "subcategories": [
            {
                "name": "3D Crystal & Touch Table Lamps",
                "description": "Viral 16-color crystal diamond rose lamps & 3D galaxy crystal balls.",
                "image_prompt": "Sparkling 16-color crystal rose diamond touch lamp casting geometric rose light patterns on clean bedside table, romantic warm luxury photography, no text",
            },
            {
                "name": "Sunset & Galaxy Star Projectors",
                "description": "Astronaut galaxy nebulas, northern lights wave lamps & sunset lights.",
                "image_prompt": "Cute astronaut galaxy star projector casting colorful nebula stars in modern aesthetic room, crisp commercial product studio photography, no text",
            },
            {
                "name": "Smart Kitchen & Sensor Lights",
                "description": "Motion sensor wardrobe LED bars, aroma humidifiers & smart home organizers.",
                "image_prompt": "Sleek rechargeable motion-sensor warm LED cabinet light bar and mist flame aroma diffuser on modern minimalist wooden shelf, warm studio photo, no text",
            },
        ],
    },
    {
        "name": "Accessories",
        "legacy_names": ["Accesories", "Mobile Accessories"],  # Automatically fixes 'Accesories' typo!
        "description": "Smart mobile holders, car gadgets, cable organizers & everyday carry accessories.",
        "image_prompt": "Foldable aluminum phone desk stand, sleek magnetic car dashboard mount and retractable 4-in-1 fast cable kit arranged on clean studio surface, commercial product photo, no text",
        "subcategories": [
            {
                "name": "Mobile Stands & Cable Kits",
                "description": "360-degree rotating phone stands, 4-in-1 cable boxes & lens kits.",
                "image_prompt": "Sleek metallic 360-degree foldable smartphone stand and compact round 4-in-1 multi charging cable travel case on white studio surface, 8k photo, no text",
            },
            {
                "name": "Car Gadgets & Vacuum Cleaners",
                "description": "High-suction wireless car vacuums, dashboard mounts & car star lights.",
                "image_prompt": "Compact cordless handheld car vacuum cleaner and magnetic MagSafe car mount on sleek dark studio surface with rim lighting, commercial photography, no text",
            },
        ],
    },
]
