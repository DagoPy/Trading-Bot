import numpy as np
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import MACD, EMAIndicator
from ta.volatility import AverageTrueRange, BollingerBands

INDICATOR_COLS = ["rsi14", "macd", "macd_signal", "macd_hist", "bb_pctb", "bb_width",
                  "atr14_pct", "close_vs_ema20", "ema20_vs_ema50", "vol_z20",
                  "ret_1", "ret_6", "ret_24"]


def add_indicators(df):
    d = df.copy()
    c, v = d["close"], d["volume"]
    d["rsi14"] = RSIIndicator(c, 14).rsi()
    m = MACD(c)
    d["macd"], d["macd_signal"], d["macd_hist"] = m.macd(), m.macd_signal(), m.macd_diff()
    bb = BollingerBands(c, 20, 2)
    d["bb_pctb"], d["bb_width"] = bb.bollinger_pband(), bb.bollinger_wband()
    d["atr14_pct"] = AverageTrueRange(d["high"], d["low"], c, 14).average_true_range() / c
    ema20 = EMAIndicator(c, 20).ema_indicator()
    ema50 = EMAIndicator(c, 50).ema_indicator()
    d["close_vs_ema20"] = c / ema20 - 1
    d["ema20_vs_ema50"] = ema20 / ema50 - 1
    d["vol_z20"] = (v - v.rolling(20).mean()) / v.rolling(20).std()
    d["ret_1"], d["ret_6"], d["ret_24"] = c.pct_change(), c.pct_change(6), c.pct_change(24)
    return d

def _zona(x, cortes, etiquetas):
    if x is None or pd.isna(x):
        return "sin_dato"
    for corte, etiqueta in zip(cortes, etiquetas):
        if x < corte:
            return etiqueta
    return etiquetas[-1]


def interpretar(ind):
    """Convierte números en etiquetas fijas (lectura determinista de indicadores)."""
    return {
        "rsi14": _zona(ind.get("rsi14"), [30, 70], ["sobreventa", "neutral", "sobrecompra"]),
        "macd_hist": _zona(ind.get("macd_hist"), [0], ["bajista", "alcista"]),
        "bb_pctb": _zona(ind.get("bb_pctb"), [0, 0.2, 0.8, 1],
                         ["bajo_banda_inferior", "zona_baja", "zona_media", "zona_alta", "sobre_banda_superior"]),
        "precio_vs_ema20": _zona(ind.get("close_vs_ema20"), [0], ["debajo_ema20", "sobre_ema20"]),
        "tendencia": _zona(ind.get("ema20_vs_ema50"), [0], ["bajista", "alcista"]),
        "volumen": _zona(ind.get("vol_z20"), [-1, 1], ["bajo", "normal", "alto"]),
    }

def snapshot(df_ind, n_candles=5):
    """Resumen compacto de la última vela cerrada: indicadores + contexto de velas."""
    last = df_ind.iloc[-1]
    ind = {k: (None if pd.isna(last[k]) else round(float(last[k]), 4)) for k in INDICATOR_COLS}
    velas = [{"t": i.strftime("%Y-%m-%d %H:%M"), "o": r.open, "h": r.high,
              "l": r.low, "c": r.close, "v": round(r.volume, 2)}
             for i, r in df_ind.tail(n_candles).iterrows()]
    return {"hora": df_ind.index[-1].isoformat(), "precio": float(last["close"]),
            "indicadores": ind, "lectura": interpretar(ind), "ultimas_velas": velas}