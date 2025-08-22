# Import Libraries that are required to adjust sys path
import sys                      # Provides access to system-specific parameters and functions
from pathlib import Path        # Offers an object-oriented interface for filesystem paths

# Adjust sys.path so we can import modules from the parent folder
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True  # Prevents _pycache_ creation

# Import Project Libraries
from processes.P00_set_packages import *

# ====================================================================================================

# Import shared functions and file paths from other folders
from processes.P04_static_lists import set_page,TESCO_BASE_URL, FRESH_FOOD, FOOD_CUPBOARD, BAKERY, FROZEN_FOOD, HEALTH_AND_BEAUTY, HOUSEHOLD, DRINKS, BABY_AND_TODDLER, PETS




# ====================================================================================================

# Set Default Download Folder for saving CSV
windows_user = getpass.getuser()
download_windows_folder = Path(f"C:/Users/{windows_user}/Downloads")

# Import Base URL and Product Group URL's
BASE = TESCO_BASE_URL
FRESH_FOOD_URL         = FRESH_FOOD
FOOD_CUPBOARD_URL      = FOOD_CUPBOARD
BAKERY_URL             = BAKERY
FROZEN_FOOD_URL        = FROZEN_FOOD
HEALTH_AND_BEAUTY_URL  = HEALTH_AND_BEAUTY
HOUSEHOLD_URL          = HOUSEHOLD
DRINKS_URL             = DRINKS
BABY_AND_TODDLER_URL   = BABY_AND_TODDLER
PETS_URL               = PETS

# Collect the per-department URLs you defined into a dict for iteration
DEPARTMENT_URLS = {
    "fresh_food":        FRESH_FOOD_URL,
    "food_cupboard":     FOOD_CUPBOARD_URL,
    "bakery":            BAKERY_URL,
    "frozen_food":       FROZEN_FOOD_URL,
    "health_and_beauty": HEALTH_AND_BEAUTY_URL,
    "household":         HOUSEHOLD_URL,
    "drinks":            DRINKS_URL,
    "baby_and_toddler":  BABY_AND_TODDLER_URL,
    "pets":              PETS_URL,
}

# Set Start URL
START_URL = FRESH_FOOD_URL

# Set configuration for page loads
HEADLESS = False        # set True for headless runs
PAGE_DELAY = 1.5        # extra settle time after tiles appear
MAX_PAGES = 250         # safety cap (avoid infinite loops if site changes)
WAIT_SECS = 15          # explicit wait for tiles to appear

# --- Price/offer regexes ---
NUM_RE       = re.compile(r"\d+(?:\.\d+)?")
CURRENCY_RE  = re.compile(r"£\s*\d+(?:\.\d{1,2})?")
PENCE_RE     = re.compile(r"\b(\d{1,2})p\b")

# A simple per-item Clubcard price line (optionally "... each")
SIMPLE_CC_PRICE_RE = re.compile(
    r"^(?:clubcard price\s*)?£\s*\d+(?:\.\d{1,2})?(?:\s*per\s*[a-zA-Z]+)?(?:\s*each)?(?:\s*clubcard price)?$",
    re.IGNORECASE
)

# Currency possibly followed by "per kg" / "per 100g" / similar
CURRENCY_WITH_PER_RE = re.compile(r"£\s*\d+(?:\.\d{1,2})?(?:\s*per\s*[a-zA-Z]+)?", re.IGNORECASE)

# Exclusions: multibuy / BOGO / meal deals / mix & match etc.
MULTIBUY_RE = re.compile(r"\b(?:any\s*)?\d+\s*for\s*£", re.IGNORECASE)         # "Any 2 for £4"
X_FOR_Y_RE  = re.compile(r"\b\d+\s*for\s*\d+\b", re.IGNORECASE)                # "4 for 3"
BOGO_RE     = re.compile(r"\bbuy\s*\d+\s*get\s*\d+\b", re.IGNORECASE)          # "Buy 1 get 1"
MEAL_RE     = re.compile(r"\bmeal deal\b|\bdine in\b|\bmix\s*&\s*match\b",
                         re.IGNORECASE)
CHEAPEST_FREE_RE = re.compile(r"\bcheapest\s+product\s+free\b", re.IGNORECASE)


def _clean(t: str | None) -> str | None:
    """Collapse whitespace and trim."""
    return re.sub(r"\s+", " ", t).strip() if t else None


def parse_clubcard_text(text: str) -> tuple[str | None, str | None]:
    """
    Returns (clubcard_price, clubcard_offer_desc).

    - Converts '75p' → '£0.75'.
    - If the line is multibuy/meal-deal/etc., returns (None, full_text).
    - If it contains a single item price (e.g. '£1.50 Save 25% Clubcard Price'
      or '£10.40 per kg Clubcard Price'), returns ('£1.50', full_text) unless
      it is a simple price-only line, in which case desc is None.
    """
    if not text:
        return (None, None)

    s = _clean(text)

    # Convert 'xxp' → '£0.xx'
    s = PENCE_RE.sub(lambda m: f"£0.{int(m.group(1)):02d}", s)

    # Exclude multibuy / BOGO / meal-deal / cheapest free etc.
    if (MULTIBUY_RE.search(s) or X_FOR_Y_RE.search(s) or BOGO_RE.search(s) or
            MEAL_RE.search(s) or CHEAPEST_FREE_RE.search(s)):
        return (None, s)

    # If it's a simple price-only line (optionally 'per kg' / 'each'), take price and no desc
    if SIMPLE_CC_PRICE_RE.match(s):
        m = CURRENCY_WITH_PER_RE.search(s)
        return (m.group(0) if m else None, None)

    # Otherwise, try to pull a single currency token (may include 'per kg')
    m = CURRENCY_WITH_PER_RE.search(s)
    if m:
        price = m.group(0)
        # Keep the descriptive text as the offer description
        return (price, s)

    # No usable price
    return (None, s)
    
def set_page(url: str, page: int) -> str:
    """
    Force a specific ?page=N on the URL.
    - Preserves existing params (sortBy, count).
    - Removes fragment (#top).
    - Removes page param when page==1 for cleaner canonical URLs.
    """
    u = urlparse(url)
    qs = parse_qs(u.query)
    if page <= 1:
        qs.pop("page", None)
    else:
        qs["page"] = [str(page)]
    new_qs = urlencode({k: v[0] for k, v in qs.items()})
    return urlunparse((u.scheme, u.netloc, u.path, u.params, new_qs, ""))  # blank fragment

# ---------- PARSER ----------
def parse_tesco_tiles_from_html(html: str, base: str = BASE) -> list[dict]:
    """Extract all fields from rendered HTML for one page of tiles."""
    soup = BeautifulSoup(html, "lxml")
    tiles = soup.select("div.a59700_VtpGGW_verticalTile")
    out: list[dict] = []

    for t in tiles:
        # Parent <li> (source of product_id and availability)
        li = t.find_parent("li")
        product_id = None
        available = None
        if li:
            if li.has_attr("data-testid"):
                m = re.search(r"\d+", li["data-testid"])
                product_id = m.group(0) if m else None
            if li.has_attr("data-auto-available"):
                available = li["data-auto-available"].lower() == "true"

        # Name & product URL
        a_title = t.select_one("h2 a.a59700_Iwyiba_titleLink")
        name = _clean(a_title.get_text()) if a_title else None
        url = urljoin(base, a_title["href"]) if a_title and a_title.has_attr("href") else None

        # Image
        img = t.select_one("img.a59700_dUMb6G_baseImage")
        image_url = img.get("src") if img else None

        # Rating & review count (both optional)
        rating = review_count = None
        rating_container = t.select_one('[data-testid="star-rating"]')
        if rating_container and rating_container.has_attr("aria-label"):
            mm = NUM_RE.search(rating_container["aria-label"])
            rating = float(mm.group(0)) if mm else None
        hint = t.select_one(".ddsweb-rating__hint")
        if hint:
            mm2 = re.search(r"\((\d+)\)", hint.get_text())
            review_count = int(mm2.group(1)) if mm2 else None

        # Standard price + unit price
        price = unit_price = None
        price_p = t.select_one(".ddsweb-price__container > p")
        if price_p:
            mm = CURRENCY_RE.search(price_p.get_text())
            price = mm.group(0) if mm else None
        unit_p = t.select_one(".ddsweb-price__subtext")
        if unit_p:
            unit_price = _clean(unit_p.get_text())  # e.g. "£0.59/100g"

        # Clubcard block (if present) — using the parser
        clubcard_price = clubcard_unit_price = offer_valid_from = offer_valid_to = None
        clubcard_offer_desc = None
        cc_text_el = t.select_one(".ddsweb-value-bar__content-text")
        if cc_text_el and "clubcard" in cc_text_el.get_text().lower():
            cc_text = _clean(cc_text_el.get_text())
            cc_price, cc_desc = parse_clubcard_text(cc_text)
            clubcard_price = cc_price
            clubcard_offer_desc = cc_desc

            cc_unit = t.select_one(".ddsweb-value-bar__content-subtext")
            if cc_unit:
                clubcard_unit_price = _clean(cc_unit.get_text())  # e.g. "(£3.33/100ml)"
            terms = t.select_one(".ddsweb-value-bar__terms")
            if terms:
                dates = re.findall(r"\d{2}/\d{2}/\d{4}", terms.get_text())
                if len(dates) == 2:
                    offer_valid_from, offer_valid_to = dates

        # Category (“Rest of shelf” link)
        cat_a = t.select_one("a.a59700_58qGOW_styledLink[href*='/groceries/en-GB/shop/']")
        category_url = cat_a.get("href") if cat_a else None
        category_full_url = urljoin(base, category_url) if category_url else None
        category_segments = None
        if category_url:
            parts = category_url.split("/shop/")[-1].split("/")
            category_segments = [p for p in parts if p and p != "en-GB"]

        # Aldi Price Match?
        aldi_price_match = False
        # Check for logo span or text
        if t.select_one(".logo.aldi-price-match") or \
           t.find(string=lambda s: s and "aldi price match" in s.lower()):
            aldi_price_match = True

        # Sponsored sash?
        sponsored = False
        for sash in t.select(".ddsweb-tag__container"):
            if "sponsored" in sash.get_text(strip=True).lower():
                sponsored = True
                break

        out.append({
            "product_id": product_id,
            "available": available,
            "name": name,
            "url": url,
            "image_url": image_url,
            "aldi_price_match": aldi_price_match,
            "price": price,
            "unit_price": unit_price,
            "clubcard_price": clubcard_price,
            "clubcard_unit_price": clubcard_unit_price,
            "clubcard_offer_desc": clubcard_offer_desc,
            "offer_valid_from": offer_valid_from,
            "offer_valid_to": offer_valid_to,
            "rating": rating,
            "review_count": review_count,
            "category_url": category_full_url,
            "category_segments": category_segments,
            "sponsored": sponsored,
        })

    return out

# ---------- FETCH ONE PAGE ----------
def fetch_tiles_one_page(url: str) -> list[dict]:
    """Load a single listing page via Selenium and return parsed tile dicts."""
    opts = Options()
    if HEADLESS:
        opts.add_argument("--headless=new")
    opts.add_argument("--start-maximized")

    # Suppress Chrome/Chromedriver logging
    opts.add_experimental_option("excludeSwitches", ["enable-logging"])
    opts.add_argument("--log-level=3")

    service = Service(log_path=os.devnull)  # hide chromedriver.exe logs too

    driver = webdriver.Chrome(service=service, options=opts)
    try:
        driver.get(url)
        # Wait until at least one product tile is present (or timeout)
        WebDriverWait(driver, WAIT_SECS).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.a59700_VtpGGW_verticalTile"))
        )
        time.sleep(PAGE_DELAY)  # let clubcard bars/prices settle
        html = driver.page_source
    finally:
        driver.quit()

    return parse_tesco_tiles_from_html(html, base=BASE)

# ---------- WALK PAGES ----------
def fetch_all_pages(start_url: str) -> pd.DataFrame:
    """
    Iterate page=1..N:
      - build URL with set_page(..., n)
      - fetch tiles
      - stop when 0 tiles found (page doesn't exist or no results)
    Returns a deduped DataFrame across all pages (dedupe by product_id).
    Handles Ctrl+C gracefully, returning partial data.
    """
    all_rows: list[dict] = []
    seen_ids: set[str] = set()

    try:
        for page in range(1, MAX_PAGES + 1):
            page_url = set_page(start_url, page)
            print(f"Fetching page {page}: {page_url}")
            t0 = time.perf_counter()
            try:
                rows = fetch_tiles_one_page(page_url)
                elapsed = time.perf_counter() - t0
            except Exception as e:
                elapsed = time.perf_counter() - t0
                print(f"  ❗ Stopping at page {page} after {elapsed:.2f}s due to error: {e}")
                break

            if not rows:
                print(f"  ⛔ No tiles found on page {page} (after {elapsed:.2f}s). Stopping.")
                break

            new_count = 0
            for r in rows:
                pid = r.get("product_id")
                if pid and pid not in seen_ids:
                    r["page"] = page
                    all_rows.append(r)
                    seen_ids.add(pid)
                    new_count += 1

            print(f"  ✓ Collected {len(rows)} tiles ({new_count} new) in {elapsed:.2f}s. Total so far: {len(all_rows)}.")

    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user (Ctrl+C). Returning partial data...")

    return pd.DataFrame(all_rows)

# ---------- WALK DEPARTMENTS ----------
def fetch_all_departments(dept_urls: dict[str, str]) -> pd.DataFrame:
    """
    Iterate through each department URL, scrape all pages, and return a single DF.
    Adds columns: department_key, department_url.
    Continues past errors and supports Ctrl+C (returns partial).
    """
    all_dfs = []
    try:
        for dept_key, dept_url in dept_urls.items():
            print(f"\n==== Department: {dept_key} ====")
            df_dept = fetch_all_pages(dept_url)
            if not df_dept.empty:
                df_dept["department_key"] = dept_key
                df_dept["department_url"] = dept_url
                all_dfs.append(df_dept)
                print(f"  → {dept_key}: {len(df_dept)} rows")
            else:
                print(f"  → {dept_key}: no rows")
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user (Ctrl+C). Returning partial department data...")

    return pd.concat(all_dfs, ignore_index=True) if all_dfs else pd.DataFrame()

# ---------- MAIN ----------
if __name__ == "__main__":
    # Save to Downloads
    out_csv = Path(download_windows_folder) / "tesco_scrape_all_pages.csv"
    df = pd.DataFrame()  # fallback in case of early exit

    try:
        # Scrape ALL departments instead of only START_URL
        df = fetch_all_departments(DEPARTMENT_URLS)
        print(f"\nFinished. Total unique tiles: {len(df)}")

        # Compact preview
        if not df.empty:
            cols = ["department_key", "page", "product_id", "name", "price",
                    "unit_price", "clubcard_price", "clubcard_offer_desc",
                    "rating", "review_count", "sponsored", "aldi_price_match"]
            existing = [c for c in cols if c in df.columns]
            print(df[existing].head(12).to_string(index=False))

    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user (Ctrl+C). Saving partial results...")

    finally:
        if not df.empty:
            out_csv.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(out_csv, index=False, encoding="utf-8-sig")
            print(f"\n✅ Data saved to {out_csv} ({len(df)} rows).")
        else:
            print("\n❌ No data to save.")