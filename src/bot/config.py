import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

MODE = os.getenv("MODE", "paper")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "")
DB_PATH = ROOT / "data" / "bot.db"
SQL_DIR = ROOT / "sql"

TIMEFRAME = "1h"

BROKER = os.getenv("BROKER", "alpaca")

SYMBOLS_ALPACA = ["BTC/USD", "ETH/USD"]
SYMBOLS_MEXC = ["BTC/USDT", "ETH/USDT"]
SYMBOLS = SYMBOLS_ALPACA if BROKER == "alpaca" else SYMBOLS_MEXC

ALPACA_KEY = os.getenv("APCA_API_KEY_ID", "")
ALPACA_SECRET = os.getenv("APCA_API_SECRET_KEY", "")

FEE_RATE = 0.0025 if BROKER == "alpaca" else 0.0005  # taker, por lado (Alpaca nivel 1: 0.25%)

START_EQUITY = 1000.0

CONTROL_TOKEN = os.getenv("CONTROL_TOKEN", "")