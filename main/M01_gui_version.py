# M03_gui_version.py

# Import Libraries that are required to adjust sys path
import sys
from pathlib import Path

# Adjust sys.path so we can import modules from the parent folder
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True

# Project package hub
from processes.P00_set_packages import *

# Explicit imports you likely already centralize; keep here if needed
from urllib.parse import urljoin
# Selenium pieces used in your working script
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Helpers from your other modules
from processes.P02_system_processes import detect_os, user_download_folder
from processes.P05_gui_elements import show_scraper_gui
from processes.P04_static_lists import (
    set_page, TESCO_BASE_URL,
    NUM_REGEX, CURRENCY_REGEX, PENCE_REGEX, SIMPLE_CC_PRICE_REGEX,
    CURRENCY_WITH_PER_REGEX, MULTIBUY_REGEX, X_FOR_Y_REGEX, BOGO_REGEX,
    MEAL_REGEX, CHEAPEST_FREE_REGEX,
)

# ----------------------------------------------------------------------------------------------------
# Config (kept from your working script)
# ----------------------------------------------------------------------------------------------------
BASE = TESCO_BASE_URL

HEADLESS   = False   # set True for headless runs
PAGE_DELAY = 1.5     # extra settle time after tiles appear
MAX_PAGES  = 250     # safety cap
WAIT_SECS  = 15      # explicit wait for tiles to appear

# Alias to your static regexes (so your old code names remain intact)
NUM_RE                 = NUM_REGEX
CURRENCY_RE            = CURRENCY_REGEX
PENCE_RE               = PENCE_REGEX
SIMPLE_CC_PRICE_RE     = SIMPLE_CC_PRICE_REGEX
CURRENCY_WITH_PER_RE   = CURRENCY_WITH_PER_REGEX
MULTIBUY_RE            = MULTIBUY_REGEX
X_FOR_Y_RE             = X_FOR_Y_REGEX
BOGO_RE                = BOGO_REGEX
MEAL_RE                = MEAL_REGEX
CHEAPEST_FREE_RE       = CHEAPEST_FREE_REGEX

# ----------------------------------------------------------------------------------------------------
# Utilities & parsing (kept from your working script; prints -> log)
# ----------------------------------------------------------------------------------------------------
def _clean(t: str | None) -> str | None:
    return re.sub(r"\s+", " ", t).strip() if t else None

def _safe_filename(name: str) -> str:
    slug = re.sub(r"[^\w\s.-]+", "", name, flags=re.UNICODE)
    slug = re.sub(r"\s+", "_", slug.strip())
    return slug or "output"

def parse_clubcard_text(text: str) -> tuple[str | None, str | None]:
    if not text:
        return (None, None)
    s = _clean(text)
    # '85p' -> '£0.85'
    s = PENCE_RE.sub(lambda m: f"£0.{int(m.group(1)):02d}", s)
    # Exclusions
    if (MULTIBUY_RE.search(s) or X_FOR_Y_RE.search(s) or BOGO_RE.search(s)
            or MEAL_RE.search(s) or CHEAPEST_FREE_RE.search(s)):
        return (None, s)
    if SIMPLE_CC_PRICE_RE.match(s):
        m = CURRENCY_WITH_PER_RE.search(s)
        return (m.group(0) if m else None, None)
    m = CURRENCY_WITH_PER_RE.search(s)
    if m:
        price = m.group(0)
        return (price, s)
    return (None, s)

def parse_tesco_tiles_from_html(html: str, base: str = BASE) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    tiles = soup.select("div.a59700_VtpGGW_verticalTile")
    out: list[dict] = []

    for t in tiles:
        li = t.find_parent("li")
        product_id = None
        available = None
        if li:
            if li.has_attr("data-testid"):
                m = re.search(r"\d+", li["data-testid"])
                product_id = m.group(0) if m else None
            if li.has_attr("data-auto-available"):
                available = li["data-auto-available"].lower() == "true"

        a_title = t.select_one("h2 a.a59700_Iwyiba_titleLink")
        name = _clean(a_title.get_text()) if a_title else None
        url = urljoin(base, a_title["href"]) if a_title and a_title.has_attr("href") else None

        img = t.select_one("img.a59700_dUMb6G_baseImage")
        image_url = img.get("src") if img else None

        rating = review_count = None
        rating_container = t.select_one('[data-testid="star-rating"]')
        if rating_container and rating_container.has_attr("aria-label"):
            mm = NUM_RE.search(rating_container["aria-label"])
            rating = float(mm.group(0)) if mm else None
        hint = t.select_one(".ddsweb-rating__hint")
        if hint:
            mm2 = re.search(r"\((\d+)\)", hint.get_text())
            review_count = int(mm2.group(1)) if mm2 else None

        price = unit_price = None
        price_p = t.select_one(".ddsweb-price__container > p")
        if price_p:
            mm = CURRENCY_RE.search(price_p.get_text())
            price = mm.group(0) if mm else None
        unit_p = t.select_one(".ddsweb-price__subtext")
        if unit_p:
            unit_price = _clean(unit_p.get_text())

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
                clubcard_unit_price = _clean(cc_unit.get_text())
            terms = t.select_one(".ddsweb-value-bar__terms")
            if terms:
                dates = re.findall(r"\d{2}/\d{2}/\d{4}", terms.get_text())
                if len(dates) == 2:
                    offer_valid_from, offer_valid_to = dates

        cat_a = t.select_one("a.a59700_58qGOW_styledLink[href*='/groceries/en-GB/shop/']")
        category_url = cat_a.get("href") if cat_a else None
        category_full_url = urljoin(base, category_url) if category_url else None
        category_segments = None
        if category_url:
            parts = category_url.split("/shop/")[-1].split("/")
            category_segments = [p for p in parts if p and p != "en-GB"]

        aldi_price_match = False
        if t.select_one(".logo.aldi-price-match") or \
           t.find(string=lambda s: s and "aldi price match" in s.lower()):
            aldi_price_match = True

        sponsored = any("sponsored" in sash.get_text(strip=True).lower()
                        for sash in t.select(".ddsweb-tag__container"))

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
        })

    return out

# ---------- FETCH ONE PAGE (Selenium) ----------
def fetch_tiles_one_page(url: str, *, log=print) -> list[dict]:
    opts = Options()
    if HEADLESS:
        opts.add_argument("--headless=new")
    opts.add_argument("--start-maximized")
    opts.add_experimental_option("excludeSwitches", ["enable-logging"])
    opts.add_argument("--log-level=3")
    service = Service(log_path=os.devnull)

    driver = webdriver.Chrome(service=service, options=opts)
    try:
        driver.get(url)
        WebDriverWait(driver, WAIT_SECS).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.a59700_VtpGGW_verticalTile"))
        )
        time.sleep(PAGE_DELAY)
        html = driver.page_source
    finally:
        driver.quit()

    return parse_tesco_tiles_from_html(html, base=BASE)

# ---------- WALK PAGES ----------
def fetch_all_pages(start_url: str, *, log=print) -> pd.DataFrame:
    all_rows: list[dict] = []
    seen_ids: set[str] = set()

    try:
        for page in range(1, MAX_PAGES + 1):
            page_url = set_page(start_url, page)
            log(f"     Page {page}: {page_url}")
            t0 = time.perf_counter()
            try:
                rows = fetch_tiles_one_page(page_url, log=log)
                elapsed = time.perf_counter() - t0
            except Exception as e:
                elapsed = time.perf_counter() - t0
                log(f"  ❗ Stopping at page {page} after {elapsed:.2f}s due to error: {e}")
                break

            if not rows:
                log(f"  ⛔ No tiles found on page {page} (after {elapsed:.2f}s). Stopping.")
                break

            new_count = 0
            for r in rows:
                pid = r.get("product_id")
                if pid and pid not in seen_ids:
                    r["page"] = page
                    all_rows.append(r)
                    seen_ids.add(pid)
                    new_count += 1

            log(f"  ✓ Collected {len(rows)} tiles ({new_count} new) in {elapsed:.2f}s. Total so far: {len(all_rows)}.")
    except KeyboardInterrupt:
        log("\n\n⚠️ Interrupted by user (Ctrl+C). Returning partial data...")

    return pd.DataFrame(all_rows)

# ---------- GUI ENTRY: scrape one selected category, save one CSV ----------
def tesco_scrape(base_url: str, category_name: str, category_url: str, download_folder: Path, **kwargs):
    log = kwargs.get("log", print)

    download_folder.mkdir(parents=True, exist_ok=True)

    log(f"\n==== Category: {category_name} ====")
    # GUI passes a full URL (from build_url), so category_url is already absolute with query params.
    df = fetch_all_pages(category_url, log=log)

    if df.empty:
        log(f"  → {category_name}: 0 rows (no data)")
        return

    df["category_name"] = category_name
    df["category_url"]  = category_url

    out_csv = download_folder / f"tesco_{_safe_filename(category_name)}.csv"
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    log(f"  💾 Saved: {out_csv}")

# ---------- MAIN ----------
if __name__ == "__main__":
    show_scraper_gui(
        user_os=detect_os(),
        download_folder=user_download_folder(),
        scrape_fn=tesco_scrape,   # GUI will pass (base_url, category_name, category_url, download_folder, log=...)
    )