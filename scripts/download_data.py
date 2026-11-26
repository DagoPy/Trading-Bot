from bot.config import SYMBOLS, TIMEFRAME
from bot.data.mexc import fetch_ohlcv_df
from bot.data.store import connect, save_ohlcv

con = connect()
for s in SYMBOLS:
    df = fetch_ohlcv_df(s, TIMEFRAME, "2025-06-01T00:00:00Z")
    save_ohlcv(con, s, TIMEFRAME, df)
    print(s, len(df), df.index.min(), df.index.max())