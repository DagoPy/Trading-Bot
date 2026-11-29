import pandas as pd

from bot.data.alpaca_data import fetch_ohlcv_alpaca


class FakeBars:
    def __init__(self, df):
        self.df = df


class FakeClient:
    def __init__(self, vacio=False):
        self.vacio = vacio

    def get_crypto_bars(self, req):
        if self.vacio:
            return FakeBars(pd.DataFrame())
        idx = pd.MultiIndex.from_product(
            [["BTC/USD"], pd.date_range("2025-01-01", periods=4, freq="h", tz="UTC")],
            names=["symbol", "timestamp"])
        df = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5,
                           "volume": 10.0, "trade_count": 5, "vwap": 1.2}, index=idx)
        return FakeBars(df)


def test_descarta_vela_sin_cerrar():
    ahora = pd.Timestamp("2025-01-01 03:30", tz="UTC")
    df = fetch_ohlcv_alpaca("BTC/USD", "1h", "2025-01-01T00:00:00Z", client=FakeClient(), ahora=ahora)
    assert len(df) == 3
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]


def test_respuesta_vacia():
    df = fetch_ohlcv_alpaca("BTC/USD", "1h", "2025-01-01T00:00:00Z", client=FakeClient(vacio=True))
    assert len(df) == 0