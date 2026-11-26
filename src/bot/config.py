import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

MODE = os.getenv("MODE", "paper")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "")
DB_PATH = ROOT / "data" / "bot.db"
SQL_DIR = ROOT / "sql"

SYMBOLS = ["BTC/USDT", "ETH/USDT"]
TIMEFRAME = "1h"