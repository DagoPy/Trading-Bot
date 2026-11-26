import numpy as np
import pandas as pd
from bot.data.mexc import fetch_ohlcv_df
from bot.features.indicators import add_indicators, INDICATOR_COLS


def _sintetico(n=300):
    rng = np.random.default_rng(42)
    close = 100 + rng.normal(0, 1, n).cumsum()
    idx = pd.date_range("2025-01-01", periods=n, freq="h", tz="UTC")
    return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1,
                         "close": close, "volume": rng.uniform(10, 100, n)}, index=idx)


def test_indicadores_sin_lookahead():
    df = _sintetico()
    full = add_indicators(df)
    parcial = add_indicators(df.iloc[:200])
    pd.testing.assert_frame_equal(full.iloc[:200][INDICATOR_COLS], parcial[INDICATOR_COLS])


class FakeEx:
    def parse8601(self, s): return 0
    def parse_timeframe(self, tf): return 3600
    def milliseconds(self): return int(3.5 * 3600 * 1000)
    def fetch_ohlcv(self, symbol, tf, since=None, limit=None):
        data = [[i * 3600 * 1000, 1, 2, 0.5, 1.5, 10] for i in range(4)]
        return [r for r in data if r[0] >= since]


def test_descarta_vela_sin_cerrar():
    df = fetch_ohlcv_df("BTC/USDT", "1h", "2024-01-01T00:00:00Z", exchange=FakeEx())
    assert len(df) == 3