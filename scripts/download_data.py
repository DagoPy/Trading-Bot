import pandas as pd

from bot.config import BROKER, SYMBOLS, TIMEFRAME
from bot.data.source import fetch_candles
from bot.data.store import connect, save_ohlcv

con = connect()
print("broker:", BROKER)
for s in SYMBOLS:
    df = fetch_candles(s, TIMEFRAME, "2025-06-01T00:00:00Z")
    save_ohlcv(con, s, TIMEFRAME, df)
    esperadas = int((df.index.max() - df.index.min()) / pd.Timedelta(TIMEFRAME)) + 1
    print(f"{s} | {len(df)} velas | {df.index.min()} -> {df.index.max()} | huecos: {esperadas - len(df)}")