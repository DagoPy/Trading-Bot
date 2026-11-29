import json
import time

import pytest
from fastapi.testclient import TestClient

from bot import config
from bot.api.app import app
from bot.data.store import connect
from bot.stats import wilson

TF = 3_600_000


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    return TestClient(app)


@pytest.fixture
def con(tmp_path, cliente):
    return connect(tmp_path / "t.db")


def _trade(con, pnl, reason="take_profit", symbol="BTC/USD", ts_e=1000, ts_s=2000):
    with con:
        con.execute("INSERT INTO paper_trades (symbol,ts_entrada,ts_salida,qty,entry_price,exit_price,"
                    "pnl,pnl_pct,fees,reason) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (symbol, ts_e, ts_s, 1.0, 100.0, 100.0 + pnl, pnl, pnl, 1.0, reason))


def test_health(cliente):
    assert cliente.get("/health").json() == {"ok": True}


def test_status_vacio(cliente):
    r = cliente.get("/status").json()
    assert r["equity"] == config.START_EQUITY
    assert r["posiciones_abiertas"] == 0 and r["bot_activo"] is False


def test_status_con_posicion_y_bot_activo(cliente, con):
    pos = {"symbol": "BTC/USD", "qty": 3.0, "entry_price": 90.0, "entry_fee": 0.5,
           "stop": 80.0, "take_profit": 120.0, "ts_entrada": 1}
    ahora = int(time.time() * 1000)
    with con:
        con.execute("INSERT INTO paper_state (id,state_json) VALUES (1,?)",
                    (json.dumps({"cash": 700.0, "positions": {"BTC/USD": pos}}),))
        con.execute("INSERT INTO ohlcv VALUES (?,?,?,?,?,?,?,?)",
                    ("BTC/USD", config.TIMEFRAME, ahora - TF, 100, 100, 100, 100.0, 1))
        con.execute("INSERT INTO procesadas VALUES (?,?,?)",
                    ("BTC/USD", config.TIMEFRAME, ahora - TF - 10 * 60_000))
    r = cliente.get("/status").json()
    assert r["equity"] == 1000.0 and r["bot_activo"] is True
    p = cliente.get("/positions").json()[0]
    assert p["precio_actual"] == 100.0 and p["pnl_pct"] == pytest.approx(11.11, abs=0.01)


def test_status_bot_inactivo(cliente, con):
    ahora = int(time.time() * 1000)
    with con:
        con.execute("INSERT INTO procesadas VALUES (?,?,?)",
                    ("BTC/USD", config.TIMEFRAME, ahora - 10 * TF))
    assert cliente.get("/status").json()["bot_activo"] is False


def test_trades_y_limit(cliente, con):
    for i in range(3):
        _trade(con, 5.0, ts_s=2000 + i)
    assert len(cliente.get("/trades").json()) == 3
    assert len(cliente.get("/trades?limit=2").json()) == 2


def test_summary(cliente, con):
    _trade(con, 9.0, "take_profit")
    _trade(con, -5.0, "stop_loss", ts_s=3000)
    r = cliente.get("/summary").json()
    assert r["operaciones"] == 2 and r["aciertos_pct"] == 50.0
    assert r["cumple_20"] is True and r["pnl_neto"] == 4.0
    assert r["salidas"] == {"take_profit": 1, "stop_loss": 1}


def test_decisions(cliente, con):
    with con:
        con.execute("INSERT INTO llm_decisions (ts_vela,symbol,timeframe,model,action,confidence,reason,"
                    "latency_s,error,input_json) VALUES (1,'BTC/USD','1h','m','HOLD',0.6,'x',2.0,NULL,'{}')")
    d = cliente.get("/decisions").json()
    assert d[0]["action"] == "HOLD" and "input_json" not in d[0]


def test_equity_acumulada(cliente, con):
    _trade(con, 10.0, ts_e=1000, ts_s=2000)
    _trade(con, -4.0, ts_e=2500, ts_s=3000)
    curva = cliente.get("/equity").json()
    assert [p["equity"] for p in curva] == [1000.0, 1010.0, 1006.0]


def test_wilson_rango():
    lo, hi = wilson(8, 25)
    assert lo == pytest.approx(17.2, abs=0.2) and hi == pytest.approx(51.6, abs=0.2)


def test_candles_en_orden(cliente, con):
    with con:
        for i in range(12):
            con.execute("INSERT INTO ohlcv VALUES (?,?,?,?,?,?,?,?)",
                        ("BTC/USD", config.TIMEFRAME, 1000 + i, 1, 2, 0.5, 1.5, 10))
    r = cliente.get("/candles", params={"symbol": "BTC/USD", "limit": 10}).json()
    assert [c["ts"] for c in r] == list(range(1002, 1012))  # las 10 más recientes, en orden


def test_candles_limit_invalido(cliente):
    assert cliente.get("/candles", params={"symbol": "BTC/USD", "limit": 3}).status_code == 422


def test_markers(cliente, con):
    _trade(con, 5.0, ts_e=1000, ts_s=2000)
    m = cliente.get("/markers", params={"symbol": "BTC/USD"}).json()
    assert [x["tipo"] for x in m] == ["entrada", "salida"]
    assert cliente.get("/markers", params={"symbol": "ETH/USD"}).json() == []


def test_control_estado_por_defecto(cliente):
    assert cliente.get("/control").json() == {"paused": False, "cerrar_todo": False}


def test_control_deshabilitado_sin_token_configurado(cliente, monkeypatch):
    monkeypatch.setattr(config, "CONTROL_TOKEN", "")
    assert cliente.post("/control/pause", headers={"X-Control-Token": "x"}).status_code == 503


def test_control_rechaza_token_invalido(cliente, monkeypatch):
    monkeypatch.setattr(config, "CONTROL_TOKEN", "secreto")
    assert cliente.post("/control/pause").status_code == 403
    assert cliente.post("/control/pause", headers={"X-Control-Token": "otro"}).status_code == 403
    assert cliente.get("/control").json()["paused"] is False


def test_pausar_reanudar_y_cerrar_todo(cliente, monkeypatch):
    monkeypatch.setattr(config, "CONTROL_TOKEN", "secreto")
    h = {"X-Control-Token": "secreto"}
    assert cliente.post("/control/pause", headers=h).json()["paused"] is True
    assert cliente.post("/control/resume", headers=h).json()["paused"] is False
    r = cliente.post("/control/close-all", headers=h).json()
    assert r["paused"] is True and r["cerrar_todo"] is True
    assert cliente.get("/status").json()["pausado"] is True