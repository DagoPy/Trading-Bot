import numpy as np
import pandas as pd

from bot.data.store import connect, save_ohlcv
from bot.execution.paper import PaperExecutor
from bot.llm.decision import Decision
from bot.runner import run_once

SYM, TF = "BTC/USDT", "1h"


def _velas(n=300):
    rng = np.random.default_rng(42)
    close = 100 + rng.normal(0, 1, n).cumsum()
    idx = pd.date_range("2025-01-01", periods=n, freq="h", tz="UTC")
    return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close,
                         "volume": rng.uniform(10, 100, n)}, index=idx)


def _vela_siguiente(df, low_factor=None):
    c = float(df["close"].iloc[-1])
    low = c * low_factor if low_factor else c - 1
    return pd.DataFrame({"open": [c], "high": [c + 1], "low": [low], "close": [c], "volume": [50.0]},
                        index=[df.index[-1] + pd.Timedelta(hours=1)])


def _entorno(tmp_path):
    con = connect(tmp_path / "t.db")
    df = _velas()
    save_ohlcv(con, SYM, TF, df)
    return con, PaperExecutor(1000.0, con=con), df


class FakeLLM:
    def __init__(self, action, conf=0.8):
        self.action, self.conf, self.calls = action, conf, 0

    def __call__(self, snap, posicion):
        self.calls += 1
        d = Decision(action=self.action, confidence=self.conf, reason="test")
        return d, {"latency_s": 0.0, "error": None, "input_json": "{}"}


def _correr(con, ex, llm, **kw):
    return run_once(con, ex, [SYM], TF, decidir_fn=llm, actualizar=False, **kw)


def test_buy_aprobado_abre_posicion(tmp_path):
    con, ex, _ = _entorno(tmp_path)
    _correr(con, ex, FakeLLM("BUY"))
    assert SYM in ex.positions


def test_hold_no_opera(tmp_path):
    con, ex, _ = _entorno(tmp_path)
    _correr(con, ex, FakeLLM("HOLD"))
    assert not ex.positions


def test_no_reprocesa_la_misma_vela(tmp_path):
    con, ex, _ = _entorno(tmp_path)
    llm = FakeLLM("HOLD")
    _correr(con, ex, llm)
    _correr(con, ex, llm)
    assert llm.calls == 1


def test_kill_switch_bloquea_entradas(tmp_path):
    con, ex, _ = _entorno(tmp_path)
    _correr(con, ex, FakeLLM("BUY"), kill_switch=True)
    assert not ex.positions


def test_sell_cierra_posicion(tmp_path):
    con, ex, df = _entorno(tmp_path)
    _correr(con, ex, FakeLLM("BUY"))
    save_ohlcv(con, SYM, TF, _vela_siguiente(df))
    _correr(con, ex, FakeLLM("SELL"))
    assert not ex.positions
    assert ex.trades[0]["reason"] == "signal"


def test_stop_loss_cierra_sin_consultar_al_llm(tmp_path):
    con, ex, df = _entorno(tmp_path)
    _correr(con, ex, FakeLLM("BUY"))
    save_ohlcv(con, SYM, TF, _vela_siguiente(df, low_factor=0.5))
    llm = FakeLLM("BUY")
    _correr(con, ex, llm)
    assert not ex.positions
    assert ex.trades[0]["reason"] == "stop_loss"
    assert llm.calls == 0