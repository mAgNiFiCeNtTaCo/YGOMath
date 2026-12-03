"""Where YGOMath keeps things. Every module gets its folders from here, never by hand.

Data folder, first match wins:
  1. the --data argument a program was started with (passed in as `data_dir`)
  2. the YGOMATH_DATA environment variable (tests and test servers use a temp folder)
  3. the live data folder: <project>\\data  (gitignored; holds ygomath.db, phone.json = the phone PIN, server.log)

The only thing read outside this project is Yugioh_NewsBot's price database, read-only, and only when the
live data folder is in use (a test server on a temp folder never looks at it unless a test hands it a path).
"""
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent      # the project folder
PACKAGE = Path(__file__).resolve().parent
WEB = PROJECT / "web"
PULL_RATES = PACKAGE / "pull_rates.json"
DEFAULTS = PACKAGE / "defaults.json"                  # fee defaults + sources, hit tiers
DB_NAME = "ygomath.db"


def live_data_dir() -> Path:
    return PROJECT / "data"


def data_dir(data_dir=None) -> Path:
    """The data folder (made if missing)."""
    if data_dir:
        d = Path(data_dir)
    elif os.environ.get("YGOMATH_DATA"):
        d = Path(os.environ["YGOMATH_DATA"])
    else:
        d = live_data_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def is_live(data_dir_) -> bool:
    """True when this is the real data folder (not a test's temp folder)."""
    try:
        return os.path.realpath(str(data_dir_)).lower() == os.path.realpath(str(live_data_dir())).lower()
    except OSError:
        return False


def db_path(data_dir_=None) -> Path:
    return data_dir(data_dir_) / DB_NAME


def newsbot_db_path() -> Path:
    """Yugioh_NewsBot's database. Opened read-only (file:...?mode=ro) and nothing else in that folder is touched:
    it also holds that project's secrets."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Yugioh_NewsBot" / "data" / "newsbot.db"
