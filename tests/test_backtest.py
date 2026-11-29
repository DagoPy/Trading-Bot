import numpy as np
import pandas as pd

from bot.backtest import backtest, buy_and_hold, con_cache, decidir_regla, metricas
from bot.data.store import connect
from bot.features.indicators import add_indicators
from bot.llm.decision import Decision

META = {"latency_s": 0.0, "error": None, "input_json": "{}"}


def _df(n=300):
    rng = np.random.default_rng(42)
    close = 100 + rng.normal(0, 1, n).cumsum()
    idx = pd.date_range("2025-01-01", periods=n, freq="h", tz="UTC")
    df = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close,
                       "volume": rng.uniform(10, 100, n)}, index=idx)
    return add_indicators(df)


def _fijo(action, conf=0.8):
    return lambda snap, pos: (Decision(action=action, confidence=conf, reason="t"), dict(META))


def test_siempre_hold_no_opera():
    r = backtest(_df(), "BTC/USD", _fijo("HOLD"), 100)
    assert r["trades"] == []
    assert r["metricas"]["retorno_%"] == 0.0


def test_buy_siempre_genera_curva_completa():
    r = backtest(_df(), "BTC/USD", _fijo("BUY"), 100)
    assert r["decisiones"]["BUY"] > 0
    assert len(r["curva"]) == 100


def test_cache_no_repite_llamadas(tmp_path):
    con = connect(tmp_path / "t.db")
    llamadas = []

    def base(snap, pos):
        llamadas.append(1)
        return Decision(action="HOLD", confidence=0.5, reason="t"), dict(META)

    f = con_cache(base, con, model="x")
    f({"precio": 1.0}, {"abierta": False})
    f({"precio": 1.0}, {"abierta": False})
    assert len(llamadas) == 1


def test_cache_no_guarda_errores(tmp_path):
    con = connect(tmp_path / "t.db")
    llamadas = []

    def base(snap, pos):
        llamadas.append(1)
        return Decision(action="HOLD", confidence=0.0, reason="f"), {**META, "error": "boom"}

    f = con_cache(base, con, model="x")
    f({"precio": 1.0}, {"abierta": False})
    f({"precio": 1.0}, {"abierta": False})
    assert len(llamadas) == 2


def test_buy_and_hold_incluye_costos():
    df = pd.DataFrame({"close": [100.0] * 10})
    assert buy_and_hold(df, 10)["retorno_%"] < 0


def test_metricas_drawdown_y_retorno():
    m = metricas([1000, 1100, 990, 1050], [], 1000)
    assert m["max_drawdown_%"] == -10.0
    assert m["retorno_%"] == 5.0


def test_regla_compra_con_lecturas_alcistas():
    snap = {"lectura": {"tendencia": "alcista", "precio_vs_ema20": "sobre_ema20",
                        "macd_hist": "alcista", "rsi14": "neutral"}}
    assert decidir_regla(snap, {"abierta": False})[0].action == "BUY"


def test_regla_vende_con_tendencia_bajista():
    snap = {"lectura": {"tendencia": "bajista", "precio_vs_ema20": "debajo_ema20",
                        "macd_hist": "bajista", "rsi14": "neutral"}}
    assert decidir_regla(snap, {"abierta": True})[0].action == "SELL"