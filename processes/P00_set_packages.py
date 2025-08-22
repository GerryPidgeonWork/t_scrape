# --- Standard library imports ---
import os                           # Interacting with the operating system (file system navigation, environment variables, etc.)
import re                           # Supports regular expression matching and manipulation
import csv
import time                         # Delays to allow pages to fully render before scraping
import getpass                      # Securely retrieve the current user's login name or prompt for a password without echoing input
import requests
import threading                    # Enables running tasks concurrently using threads (e.g., background processing)
import queue                        # Thread-safe logging/communication between scraper and GUI
import tkinter as tk                # Core Tkinter GUI toolkit
from datetime import date, datetime # Work with calendar dates and timestamps
from urllib.parse import (          # Safe URL parsing & construction
    urljoin,                        # Combine base + relative URL
    urlparse,                       # Break a URL into components
    urlunparse,                     # Rebuild a URL from components
    parse_qs,                       # Parse querystring params (?page=2 etc.)
    urlencode)                      # Encode dict of params back to querystring
from tkinter import ttk, messagebox # Tkinter themed widgets + popup dialogs
from typing import Iterable

# --- Third-party imports ---
import pandas as pd                 # Store results in DataFrame and export to CSV
from bs4 import BeautifulSoup       # Parse HTML to extract product data

# --- Selenium (browser automation) ---
from selenium import webdriver                                      # Control Chrome browser instance
from selenium.webdriver.chrome.options import Options               # Configure Chrome (headless, window size, etc.)
from selenium.webdriver.common.by import By                         # Element locators (CSS selectors, XPath, etc.)
from selenium.webdriver.support.ui import WebDriverWait             # Explicit waits for page elements to appear
from selenium.webdriver.support import expected_conditions as EC    # Built-in wait conditions (element clickable, present, etc.)
from selenium.webdriver.chrome.service import Service               # Manage ChromeDriver service (start/stop logging, etc.)