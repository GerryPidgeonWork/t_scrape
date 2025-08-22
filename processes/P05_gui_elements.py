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
from processes.P04_static_lists import TESCO_BASE_URL, CATEGORIES, build_url




# ====================================================================================================

BASE = TESCO_BASE_URL

# ---------- Build the GUI data from your static list ----------
def _cat_index(cat_key: str) -> int:
    try:
        return int(cat_key.split("_")[1])
    except Exception:
        return 999

def make_category_map() -> dict[str, str]:
    mapping = {}
    for _, entry in sorted(CATEGORIES.items(), key=lambda kv: _cat_index(kv[0])):
        name = (entry.get("category_name") or "").strip()
        rel  = (entry.get("url") or "").strip()
        if name and rel:
            mapping[name] = build_url(rel)
    return mapping

def make_selected_flags() -> dict[str, bool]:
    flags = {}
    for _, entry in sorted(CATEGORIES.items(), key=lambda kv: _cat_index(kv[0])):
        name = (entry.get("category_name") or "").strip()
        rel  = (entry.get("url") or "").strip()
        if name and rel:
            flags[name] = bool(entry.get("gui_tick_selected", False))
    return flags

CATEGORY_MAP   = make_category_map()   # {'Fresh Food': full_url, ...}
SELECTED_FLAGS = make_selected_flags() # {'Fresh Food': True/False, ...}

# ---------- Default (sim) scraper so GUI is runnable without your real one ----------
def default_scrape_fn(base_url: str, category_name: str, category_url: str, download_folder: Path, **kwargs):
    import time, random
    log = kwargs.get("log", print)
    log(f"   (sim) scraping {category_name}")
    time.sleep(0.3 + random.random() * 0.7)

# ---------- GUI ----------
def show_scraper_gui(
    base_url: str = BASE,
    user_os: str | None = None,
    download_folder: Path | None = None,
    scrape_fn = default_scrape_fn,
):
    # Thread-safe logger (writes to the Text widget)
    log_q = queue.Queue()

    def log(msg: str):
        log_q.put(msg)

    def drain_log_queue():
        try:
            while True:
                line = log_q.get_nowait()
                log_text.configure(state="normal")
                log_text.insert("end", line + "\n")
                log_text.see("end")
                log_text.configure(state="disabled")
        except queue.Empty:
            pass
        root.after(100, drain_log_queue)

    # Build GUI
    root = tk.Tk()
    root.title("Tesco Scraper – Category Selector")
    root.geometry("1200x800")

    # Header
    header = ttk.Frame(root, padding=(12, 12))
    header.pack(fill="x")
    ttk.Label(header, text="Select categories to scrape", font=("Segoe UI", 12, "bold")).pack(anchor="w")
    if user_os:
        ttk.Label(header, text=f"OS: {user_os}", foreground="#555").pack(anchor="w")
    if base_url:
        ttk.Label(header, text=f"Base URL: {base_url}", foreground="#555").pack(anchor="w")
    if download_folder:
        ttk.Label(header, text=f"Download to: {download_folder}", foreground="#555").pack(anchor="w", pady=(0,4))

    # Checkbox area
    checks_frame = ttk.LabelFrame(root, text="Categories", padding=(12, 8))
    checks_frame.pack(fill="x", padx=12)

    check_vars = {}
    col_count = 3
    for idx, name in enumerate(CATEGORY_MAP.keys()):
        check_vars[name] = tk.BooleanVar(value=SELECTED_FLAGS.get(name, False))
        r, c = divmod(idx, col_count)
        ttk.Checkbutton(checks_frame, text=name, variable=check_vars[name]) \
            .grid(row=r, column=c, sticky="w", padx=6, pady=4)

    for c in range(col_count):
        checks_frame.grid_columnconfigure(c, weight=1)

    # Helpers
    def current_selection() -> list[tuple[str, str]]:
        return [(name, CATEGORY_MAP[name]) for name, var in check_vars.items() if var.get()]

    # Buttons row
    btns = ttk.Frame(root, padding=(12, 8))
    btns.pack(fill="x")

    def do_select_all():
        for var in check_vars.values():
            var.set(True)

    def do_clear_all():
        for var in check_vars.values():
            var.set(False)

    def do_preview():
        # Clear log first
        log_text.configure(state="normal"); log_text.delete("1.0", "end"); log_text.configure(state="disabled")
        selected = current_selection()
        log("—" * 40)
        if not selected:
            log("No categories selected.")
        else:
            log(f"Selected {len(selected)} categor{'y' if len(selected)==1 else 'ies'} to scrape:")
            for i, (nm, url) in enumerate(selected, 1):
                log(f"  {i}. {nm} — {url}")
        log("—" * 40)

    # Run scrape in a thread
    def run_scrape_thread():
        selected = current_selection()
        if not selected:
            messagebox.showwarning("Nothing selected", "Please select at least one category.")
            return

        start_btn.config(state="disabled")
        select_all_btn.config(state="disabled")
        clear_all_btn.config(state="disabled")
        preview_btn.config(state="disabled")
        close_btn.config(state="disabled")
        progress["value"] = 0
        progress["maximum"] = len(selected)

        def work():
            try:
                log(f"Starting scrape to: {download_folder}")
                log("Starting with the following selection:")
                for i, (nm, url) in enumerate(selected, 1):
                    log(f"  {i}. {nm} — {url}")
                log("—" * 40)

                for i, (cat_name, cat_url) in enumerate(selected, start=1):
                    log(f"→ {i}/{len(selected)} | {cat_name}")
                    try:
                        # PASS THE LOGGER so your scraper logs into the GUI
                        scrape_fn(base_url, cat_name, cat_url, download_folder, log=log)
                        log(f"   ✓ Completed: {cat_name}")
                    except Exception as e:
                        log(f"   ✗ Failed: {cat_name} | {e}")
                    finally:
                        root.after(0, lambda v=i: progress.config(value=v))
                log("All done.")
            finally:
                root.after(0, lambda: start_btn.config(state="normal"))
                root.after(0, lambda: select_all_btn.config(state="normal"))
                root.after(0, lambda: clear_all_btn.config(state="normal"))
                root.after(0, lambda: preview_btn.config(state="normal"))
                root.after(0, lambda: close_btn.config(state="normal"))

        threading.Thread(target=work, daemon=True).start()

    select_all_btn = ttk.Button(btns, text="Select All", command=do_select_all)
    clear_all_btn  = ttk.Button(btns, text="Clear All",  command=do_clear_all)
    preview_btn    = ttk.Button(btns, text="Preview Selection", command=do_preview)
    start_btn      = ttk.Button(btns, text="Start Scrape", command=run_scrape_thread)
    close_btn      = ttk.Button(btns, text="Close", command=root.destroy)

    select_all_btn.pack(side="left")
    clear_all_btn.pack(side="left", padx=(8, 0))
    preview_btn.pack(side="left", padx=(8, 0))
    start_btn.pack(side="right")
    close_btn.pack(side="right", padx=(0, 8))

    # Progress
    pframe = ttk.Frame(root, padding=(12, 0))
    pframe.pack(fill="x")
    progress = ttk.Progressbar(pframe, mode="determinate")
    progress.pack(fill="x")

    # Log output
    log_frame = ttk.LabelFrame(root, text="Log", padding=(12, 8))
    log_frame.pack(fill="both", expand=True, padx=12, pady=(8, 12))
    log_text = tk.Text(log_frame, height=14, wrap="word", state="disabled")
    log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=log_text.yview)
    log_text.configure(yscrollcommand=log_scroll.set)
    log_text.pack(side="left", fill="both", expand=True)
    log_scroll.pack(side="right", fill="y")

    # Start log drainer
    drain_log_queue()
    log("Ready.")

    root.mainloop()

# Quick test
if __name__ == "__main__":
    show_scraper_gui()