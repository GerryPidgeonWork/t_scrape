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





# ====================================================================================================

# ----------------------------------------------------------------------------------------------------
# Regex Patterns
# ----------------------------------------------------------------------------------------------------

# --- Price/offer regexes ---
NUM_REGEX       = re.compile(r"\d+(?:\.\d+)?")
CURRENCY_REGEX  = re.compile(r"£\s*\d+(?:\.\d{1,2})?")
PENCE_REGEX     = re.compile(r"\b(\d{1,2})p\b")

# Pattern for extracting Clubcard Price, when not a multibuy offer
SIMPLE_CC_PRICE_REGEX = re.compile(r"^(?:clubcard price\s*)?£\s*\d+(?:\.\d{1,2})?(?:\s*per\s*[a-zA-Z]+)?(?:\s*each)?(?:\s*clubcard price)?$", re.IGNORECASE)

# Currency possibly followed by "per kg" / "per 100g" / similar
CURRENCY_WITH_PER_REGEX = re.compile(r"£\s*\d+(?:\.\d{1,2})?(?:\s*per\s*[a-zA-Z]+)?", re.IGNORECASE)

# Dealing with Multibuy Clubcard Offers
MULTIBUY_REGEX      = re.compile(r"\b(?:any\s*)?\d+\s*for\s*£", re.IGNORECASE)
X_FOR_Y_REGEX       = re.compile(r"\b\d+\s*for\s*\d+\b", re.IGNORECASE)
BOGO_REGEX          = re.compile(r"\bbuy\s*\d+\s*get\s*\d+\b", re.IGNORECASE)
MEAL_REGEX          = re.compile(r"\bmeal deal\b|\bdine in\b|\bmix\s*&\s*match\b", re.IGNORECASE)
CHEAPEST_FREE_REGEX = re.compile(r"\bcheapest\s+product\s+free\b", re.IGNORECASE)

# ----------------------------------------------------------------------------------------------------
# Static URL's, base and category
# ----------------------------------------------------------------------------------------------------

# Base URL
TESCO_BASE_URL = "https://www.tesco.com"

CATEGORIES = {
    "cat_1": {"category_name": "Fresh Food", "url": "/groceries/en-GB/shop/fresh-food/all", "gui_tick_selected": True},
    "cat_2": {"category_name": "Food Cupboard", "url": "/groceries/en-GB/shop/food-cupboard/all", "gui_tick_selected": True},
    "cat_3": {"category_name": "Bakery", "url": "/groceries/en-GB/shop/bakery/all", "gui_tick_selected": True},
    "cat_4": {"category_name": "Frozen Food", "url": "/groceries/en-GB/shop/frozen-food/all", "gui_tick_selected": True},
    "cat_5": {"category_name": "Drinks", "url": "/groceries/en-GB/shop/drinks/all", "gui_tick_selected": True},
    "cat_6": {"category_name": "Smoke Shop", "url": "/groceries/en-GB/shop/kiosk/all", "gui_tick_selected": True},
    "cat_7": {"category_name": "Health & Beauty", "url": "/groceries/en-GB/shop/health-and-beauty/all", "gui_tick_selected": False},
    "cat_8": {"category_name": "Household", "url": "/groceries/en-GB/shop/household/all", "gui_tick_selected": False},
    "cat_9": {"category_name": "Baby & Toddler", "url": "/groceries/en-GB/shop/baby-and-toddler/all", "gui_tick_selected": False},
    "cat_10": {"category_name": "Pets", "url": "/groceries/en-GB/shop/pets/all", "gui_tick_selected": False},
    "cat_11": { "category_name": "", "url": "", "gui_tick_selected": False},
    "cat_12": {"category_name": "", "url": "", "gui_tick_selected": False},
    "cat_13": {"category_name": "", "url": "", "gui_tick_selected": False},
    "cat_14": {"category_name": "", "url": "", "gui_tick_selected": False},
    "cat_15": {"category_name": "", "url": "", "gui_tick_selected": False}
}

# Configure listing defaults
PAGE_SIZE = 48  # set 24 or 48
DEFAULT_QUERY = {"sortBy": "relevance", "page": "1", "count": str(PAGE_SIZE)}

# ----------------------------------------------------------------------------------------------------
# URL helpers
# ----------------------------------------------------------------------------------------------------

def build_url(relative_path: str, query_params: dict | None = None) -> str:
    """Build a full listing URL from a relative category path and optional query."""
    base_plus_path = urljoin(TESCO_BASE_URL, relative_path)
    params = DEFAULT_QUERY if query_params is None else query_params
    return f"{base_plus_path}?{urlencode(params)}" if params else base_plus_path

def set_page(url: str, page: int) -> str:
    """Return `url` with ?page=<page> applied, preserving other query params."""
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    query["page"] = [str(max(1, page))]
    new_query = urlencode({k: v[0] for k, v in query.items()})
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, ""))

# ----------------------------------------------------------------------------------------------------
# Build seed URL dicts from CATEGORIES
# ----------------------------------------------------------------------------------------------------

def _valid_categories():
    """Non-empty URL entries only."""
    return {k: v for k, v in CATEGORIES.items() if (v.get("url") or "").strip()}

def _enabled_categories():
    """GUI-selected entries with non-empty URL."""
    return {k: v for k, v in _valid_categories().items() if v.get("gui_tick_selected", False)}

def get_seed_urls(selected_only: bool = False) -> dict[str, str]:
    """
    Build seed URLs for categories.

    Args:
        selected_only: If True, only include categories ticked in GUI.
                       If False, include all categories with non-empty URLs.

    Returns:
        dict mapping category key (e.g., "cat_1") → full URL
    """
    pool = _enabled_categories() if selected_only else _valid_categories()
    return {cat_key: build_url(entry["url"]) for cat_key, entry in pool.items()}

def seed_url_for(key_or_name: str, *, use_selected: bool = False, query_params: dict | None = None) -> str:
    """
    Get a full URL by cat key (e.g., 'cat_3') or by category_name (case-insensitive).
    Set use_selected=True to limit to GUI-ticked categories.
    """
    pool = _enabled_categories() if use_selected else _valid_categories()

    # Direct key match
    if key_or_name in pool:
        return build_url(pool[key_or_name]["url"], query_params)

    # Match by category_name (case-insensitive)
    key_or_name_norm = key_or_name.strip().lower()
    for k, v in pool.items():
        if v.get("category_name", "").strip().lower() == key_or_name_norm:
            return build_url(v["url"], query_params)

    valid_keys = ", ".join(pool.keys())
    raise KeyError(f"Unknown category '{key_or_name}'. Valid keys: {valid_keys}")