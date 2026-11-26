import ccxt
import pandas as pd

COLS = ["ts", "open", "high", "low", "close", "volume"]


def fetch_ohlcv_df(symbol, timeframe, since_iso, limit=500, exchange=None):
    ex = exchange or ccxt.mexc({"enableRateLimit": True})
    since = ex.parse8601(since_iso)
    step = ex.parse_timeframe(timeframe) * 1000
    now = ex.milliseconds()
    rows = []
    while since <= now:
        batch = ex.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
        if not batch:
            break
        rows.extend(batch)
        nxt = batch[-1][0] + step
        if nxt <= since:  # sin progreso
            break
        since = nxt

    df = pd.DataFrame(rows, columns=COLS).drop_duplicates("ts").sort_values("ts")
    df = df[df["ts"] + step <= now]  # descarta la vela aún sin cerrar
    df.index = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
    return df