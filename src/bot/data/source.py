from bot.config import BROKER


def fetch_candles(symbol, timeframe, since_iso, exchange=None):
    """Descarga velas desde la fuente del broker configurado en BROKER."""
    if BROKER == "alpaca":
        from bot.data.alpaca_data import fetch_ohlcv_alpaca
        return fetch_ohlcv_alpaca(symbol, timeframe, since_iso)
    from bot.data.mexc import fetch_ohlcv_df
    return fetch_ohlcv_df(symbol, timeframe, since_iso, exchange=exchange)