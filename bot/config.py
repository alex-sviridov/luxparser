# -*- coding: utf-8 -*-
"""Centralized configuration for the INL bot project."""

import os
import logging
from pathlib import Path

from dotenv import load_dotenv

# Project root is the parent of the bot/ directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load .env once from project root
load_dotenv(PROJECT_ROOT / ".env")

# --- Directories ---
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# --- Environment variables ---
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "")
DB_PATH = os.environ.get("DB_PATH", str(DATA_DIR / "courses.db"))

# Resolve relative DB_PATH against PROJECT_ROOT
if not os.path.isabs(DB_PATH):
    DB_PATH = str(PROJECT_ROOT / DB_PATH)

# --- Touchfile for notification state ---
TOUCHFILE = DATA_DIR / ".last_notify"

# --- Scraper URLs ---
SCRAPER_LANGUAGES = {
    "French": "https://myinl.inll.lu/language/french-27",
    "Luxembourgish": "https://myinl.inll.lu/language/luxembourgish-85",
    "English": "https://myinl.inll.lu/language/english-1",
}
SCRAPER_BASE_URL = "https://myinl.inll.lu/"

# --- Shared constants ---
LANGUAGE_FLAGS = {
    "English": "\U0001f1ec\U0001f1e7",
    "French": "\U0001f1eb\U0001f1f7",
    "German": "\U0001f1e9\U0001f1ea",
    "Luxembourgish": "\U0001f1f1\U0001f1fa",
}


def setup_logging():
    """Configure logging for the entire application."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
