import pandas as pd
from alpaca.data.historical import CryptoHistoricalDataClient
from alpaca.data.requests import CryptoBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

COLS = ["open", "high", "low", "close", "volume"]

_TF = {
    "1m": (1, TimeFrameUnit.Minute), "5m": (5, TimeFrameUnit.Minute),
    "15m": (15, TimeFrameUnit.Minute), "30m": (30, TimeFrameUnit.Minute),
    "1h": (1, TimeFrameUnit.Hour), "4h": (4, TimeFrameUnit.Hour),
    "1d": (1, TimeFrameUnit.Day),
}
_SEGUNDOS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}


def fetch_ohlcv_alpaca(symbol, timeframe, since_iso, client=None, ahora=None):
    """Velas cerradas de cripto desde Alpaca. Misma forma que fetch_ohlcv_df de MEXC."""
    client = client or CryptoHistoricalDataClient()
    n, unidad = _TF[timeframe]
    start = pd.Timestamp(since_iso)
    req = CryptoBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame(n, unidad),
                            start=start.to_pydatetime())
    raw = client.get_crypto_bars(req).df
    if raw.empty:
        return pd.DataFrame(columns=COLS, index=pd.DatetimeIndex([], tz="UTC"))

    df = raw.xs(symbol, level="symbol") if isinstance(raw.index, pd.MultiIndex) else raw
    df = df[COLS].astype(float)
    df.index = pd.to_datetime(df.index, utc=True)
    df = df[~df.index.duplicated()].sort_index()

    ahora = ahora if ahora is not None else pd.Timestamp.now(tz="UTC")
    return df[df.index + pd.Timedelta(seconds=_SEGUNDOS[timeframe]) <= ahora]  # sin vela abierta