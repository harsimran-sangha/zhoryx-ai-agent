# 📱 Zhoryx Pro AI Agent — 100% iPhone + Codemagic Mac Setup Guide

Built specifically for **`https://zhoryx.store.shoopy.in/`** (`STORE_ID: 468355`, `ORG_ID: 463061`) to run **24/7 on your Codemagic Mac machine** controlled **100% from your iPhone (Zero PC needed)**.

---

## ✨ Everything This Agent Does Automatically
1. **Fixes, Creates & Rearranges Categories + Sub-Categories + Photos:**
   - Automatically fixes `"Accesories"` ➡️ **`"Accessories"`**.
   - Builds a full **Parent Category ➡️ Sub-Category** hierarchy (*Viral & Trending Gadgets*, *Watches*, *Electronic Products*, *Home Decor Products*, *Accessories* + 14 conversion-focused Sub-Categories) and generates eye-catching `1024×1024` cover photos for all of them.
   - Rearranges your storefront category display order so the most viral categories appear first.
2. **Meesho-First Lowest Price + Highest Rating Sourcing:**
   - Hunts **Meesho (`meesho.com`)** hard across 3 search passes using Google Search Grounding + Mac Safari WebKit.
   - Compares matching listings and picks the **Lowest ₹ Price with High ★ Rating (≥ 3.9★ preferred)**.
   - **Flipkart Fallback:** Only checks Flipkart if all 3 Meesho passes find zero listings and the item is ultra-viral.
3. **Smart Dynamic Profit Margin Calculator (`pricing_engine.py`):**
   - Automatically adds your margin tier based on Meesho cost:
     - ₹120 on Meesho ➡️ **₹249 on Shoopy** *(+₹129 margin, MRP ₹599)*
     - **₹200 on Meesho ➡️ ₹349 on Shoopy** *(+₹149 margin, MRP ₹699)*
     - ₹280 on Meesho ➡️ **₹449 on Shoopy** *(+₹169 margin, MRP ₹899)*
     - ₹500 on Meesho ➡️ **₹749 on Shoopy** *(+₹249 margin, MRP ₹1,499)*
4. **4–5 Eye-Catching `1024×1024` Photos Per Product:**
   - Combines clean HD supplier shots + 5-angle commercial studio & lifestyle photography (Hero Pedestal, Real-Life Lifestyle, Macro Detail, 45° Studio, Flat-Lay) uploaded straight to Shoopy's fast CDN.
5. **Private iPhone Supplier Link Vault (Hidden from Customers!):**
   - Saves every exact Meesho/Flipkart product link, supplier cost, your Shoopy price, your ₹ margin, ★ rating, and SKU (`ZRX-M0101`) inside **`SUPPLIER_DASHBOARD.html`**, **`SUPPLIER_LINKS.md`**, and **`supplier_vault.csv`** right in your **private Codemagic Build Artifacts** (and your **Private GitHub Repo**)!

---

## 📲 Step-by-Step Setup Using ONLY Your iPhone (5 Minutes)

### Step 1: Unzip & Upload to a Private GitHub Repo on iPhone
1. Download **`zhoryx-codemagic-iphone.zip`** from this chat onto your iPhone (it saves to your **Files** app → *Downloads*).
2. Open the **Files** app on your iPhone → tap **`zhoryx-codemagic-iphone.zip`** once. iOS automatically unzips it into a folder called `zhoryx-codemagic-agent` containing **9 flat files** (including `codemagic.yaml`).
3. Open **Safari** on your iPhone → go to **[github.com/new](https://github.com/new)**:
   - Repository name: `zhoryx-ai-agent`
   - Visibility: Select **🔒 Private** *(important so your Meesho links stay 100% private!)*
   - Tap **Create repository**.
4. On the next screen, tap **"uploading an existing file"** → tap **"choose your files"** → **Choose Files**:
   - Open the unzipped `zhoryx-codemagic-agent` folder, tap **Select All** (all 9 files so `codemagic.yaml` sits right at the root!), tap **Open**, and tap **Commit changes**.

---

### Step 2: Get Your Free Gemini AI Key on iPhone (30 sec)
1. Open **[aistudio.google.com/apikey](https://aistudio.google.com/apikey)** in Safari on your iPhone.
2. Tap **Create API key** → tap **Copy**.

---

### Step 3: Connect Your Repo in Codemagic on iPhone
1. Open **[codemagic.io](https://codemagic.io)** in Safari on your iPhone.
2. Add/select your **`zhoryx-ai-agent`** repository (choose **codemagic.yaml** configuration).
3. Tap **Environment variables** and add to group **`zhoryx_secrets`**:
   - Variable 1: Name = `GEMINI_API_KEY` | Value = *(paste your Gemini key)* | Group = `zhoryx_secrets` (tick **Secure**)
   - *(Optional)* Variable 2: Name = `GITHUB_PAT` | Value = *(a GitHub Personal Access Token if you ALSO want `SUPPLIER_LINKS.md` auto-pushed into your GitHub repo files; even without this, Codemagic saves `SUPPLIER_DASHBOARD.html` right on every build page!)*

---

### Step 4: Connect Your Shoopy Store From iPhone (No PC Needed! Pick Either Way)

#### Way A — Right Inside Codemagic in 2 Taps (Easiest!)
1. In Codemagic on your iPhone, tap **Start new build** → select workflow **`📲 Step 1 (iPhone Login): Send Shoopy OTP`** → tap **Start new build**.
2. You’ll get a 4-digit Shoopy OTP on WhatsApp / SMS (`7589165013`).
3. Immediately tap **Start new build** → select workflow **`🔑 Step 2 (iPhone Login): Enter 4-Digit OTP & Save Session`** → type the 4-digit OTP into `otp_code` → tap **Start new build**. Done!

#### Way B — iPhone Safari 1-Tap Bookmarklet (Alternative if OTP endpoint changes)
1. Sign into **`https://web.shoopy.in`** in Safari on your iPhone using your OTP.
2. Bookmark any page in Safari, then tap **Bookmarks → Edit**, tap that bookmark, and replace its URL with:
   ```javascript
   javascript:prompt('Tap Select All -> Copy:',localStorage.getItem('access_token'))
   ```
3. While viewing `web.shoopy.in` in Safari, tap Bookmarks and tap that bookmark — an iPhone box pops up with your token! Copy it and add it as `SHOOPY_ACCESS_TOKEN` inside group **`zhoryx_secrets`** in Codemagic.

---

### Step 5: Turn On 24/7 Automatic Schedule on Codemagic Mac!
1. First, test 1 live run: Tap **Start new build** → select **`🚀 Zhoryx 24/7 Trendy Meesho -> Shoopy AI Agent`** → tap **Start new build**.
2. Then turn on automatic background mode:
   - In Codemagic, open **Scheduled builds** → **Add schedule**:
   - Select branch `main` and workflow **`🚀 Zhoryx 24/7 Trendy Meesho -> Shoopy AI Agent`**.
   - Pick your schedule (e.g., **Every day at 9:00 AM & 9:00 PM IST**) and tap **Save**!

---

## 🔒 Where Do I See My Private Meesho Links & Margins on My iPhone?
Every time the Mac agent finishes a build on Codemagic:
1. Open that build in **Codemagic on your iPhone** and look under **Artifacts** at the top:
   - Tap **`SUPPLIER_DASHBOARD.html`** ➡️ opens a sleek dark-mode iPhone app view with a search bar (`ZRX-M0101`), product photo, **Meesho Cost vs Shoopy Price vs Your ₹ Margin**, ★ rating, and a 1-tap **"🛍️ Buy on Meesho ↗"** button that opens straight in your **Meesho iPhone App**!
   - Or tap **`supplier_vault.csv`** ➡️ previews natively in iPhone Safari / Apple Numbers!
   - *(And if you added `GITHUB_PAT`, `private_vault/SUPPLIER_LINKS.md` is also updated inside your Private GitHub Repo!)*
