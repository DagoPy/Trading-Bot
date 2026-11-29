import json
import secrets
import sqlite3
import time
from contextlib import closing

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from bot import config
from bot.data.store import connect, get_control, set_control
from bot.stats import resumen

app = FastAPI(title="Trading Bot API", version="0.1.0")
app.add_middleware(CORSMiddleware,
                   allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET", "POST"], allow_headers=["*"])

TF_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
         "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def _db():
    con = connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    return closing(con)


def _rows(con, sql, params=()):
    return [dict(r) for r in con.execute(sql, params).fetchall()]


def _estado(con):
    row = con.execute("SELECT state_json FROM paper_state WHERE id=1").fetchone()
    if not row:
        return {"cash": config.START_EQUITY, "positions": {}}
    return json.loads(row["state_json"])


def _ultimo_precio(con, symbol):
    r = con.execute("SELECT close FROM ohlcv WHERE symbol=? AND timeframe=? ORDER BY ts DESC LIMIT 1",
                    (symbol, config.TIMEFRAME)).fetchone()
    return r["close"] if r else None


def _posiciones(con, estado):
    out = []
    for s, p in estado["positions"].items():
        precio = _ultimo_precio(con, s)
        valor = p["qty"] * precio if precio else None
        out.append({**p, "precio_actual": precio, "valor": valor,
                    "pnl_pct": round((precio / p["entry_price"] - 1) * 100, 2) if precio else None})
    return out


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/status")
def status():
    with _db() as con:
        estado = _estado(con)
        pos = _posiciones(con, estado)
        equity = estado["cash"] + sum(p["valor"] or 0 for p in pos)
        ult = con.execute("SELECT MAX(ts_vela) AS t FROM procesadas").fetchone()["t"]
        dec = con.execute("SELECT MAX(created_at) AS t FROM llm_decisions").fetchone()["t"]
        tf = TF_MS.get(config.TIMEFRAME, 3_600_000)
        retraso_min = None if ult is None else round((time.time() * 1000 - (ult + tf)) / 60_000, 1)
        activo = retraso_min is not None and retraso_min < (tf / 60_000) + 5
        return {"mode": config.MODE, "broker": config.BROKER, "timeframe": config.TIMEFRAME,
                "symbols": config.SYMBOLS, "cash": round(estado["cash"], 2),
                "equity": round(equity, 2), "posiciones_abiertas": len(pos),
                "ultima_vela_procesada": ult, "retraso_min": retraso_min,
                "bot_activo": activo,  # heurística: la última vela procesada es reciente
                "pausado": get_control(con)["paused"],
                "ultima_decision": dec}


@app.get("/positions")
def positions():
    with _db() as con:
        return _posiciones(con, _estado(con))


@app.get("/trades")
def trades(limit: int = Query(50, ge=1, le=500)):
    with _db() as con:
        return _rows(con, "SELECT * FROM paper_trades ORDER BY ts_salida DESC LIMIT ?", (limit,))


@app.get("/decisions")
def decisions(limit: int = Query(50, ge=1, le=500)):
    with _db() as con:
        return _rows(con, "SELECT id, ts_vela, symbol, action, confidence, reason, latency_s, error, "
                          "created_at FROM llm_decisions ORDER BY id DESC LIMIT ?", (limit,))


@app.get("/equity")
def equity():
    """Curva con operaciones cerradas: capital inicial + PnL acumulado (sin posiciones abiertas)."""
    with _db() as con:
        ts = _rows(con, "SELECT ts_entrada, ts_salida, pnl FROM paper_trades ORDER BY ts_salida")
    if not ts:
        return []
    acum = config.START_EQUITY
    out = [{"ts": ts[0]["ts_entrada"], "equity": round(acum, 2)}]
    for t in ts:
        acum += t["pnl"]
        out.append({"ts": t["ts_salida"], "equity": round(acum, 2)})
    return out


@app.get("/summary")
def summary():
    with _db() as con:
        return resumen(_rows(con, "SELECT symbol, pnl, fees, reason FROM paper_trades"))

@app.get("/candles")
def candles(symbol: str = Query(...), limit: int = Query(300, ge=10, le=2000)):
    with _db() as con:
        rows = _rows(con, "SELECT ts, open, high, low, close FROM ohlcv "
                          "WHERE symbol=? AND timeframe=? ORDER BY ts DESC LIMIT ?",
                     (symbol, config.TIMEFRAME, limit))
    rows.reverse()
    return rows

@app.get("/markers")
def markers(symbol: str = Query(...)):
    """Entradas y salidas del símbolo (incluye la posición abierta, si la hay)."""
    with _db() as con:
        trades = _rows(con, "SELECT ts_entrada, ts_salida, pnl, reason FROM paper_trades WHERE symbol=?",
                       (symbol,))
        abierta = _estado(con)["positions"].get(symbol)
    out = []
    for t in trades:
        out.append({"ts": t["ts_entrada"], "tipo": "entrada"})
        out.append({"ts": t["ts_salida"], "tipo": "salida", "pnl": t["pnl"], "motivo": t["reason"]})
    if abierta:
        out.append({"ts": abierta["ts_entrada"], "tipo": "entrada"})
    return sorted(out, key=lambda m: m["ts"])

def _auth(x_control_token: str = Header(default="")):
    if not config.CONTROL_TOKEN:
        raise HTTPException(503, "Control deshabilitado: define CONTROL_TOKEN en .env")
    if not secrets.compare_digest(x_control_token.encode(), config.CONTROL_TOKEN.encode()):
        raise HTTPException(403, "Token inválido")


@app.get("/control")
def control_estado():
    with _db() as con:
        return get_control(con)


@app.post("/control/pause", dependencies=[Depends(_auth)])
def pausar():
    with _db() as con:
        set_control(con, "paused", True)
        return get_control(con)


@app.post("/control/resume", dependencies=[Depends(_auth)])
def reanudar():
    with _db() as con:
        set_control(con, "paused", False)
        return get_control(con)


@app.post("/control/close-all", dependencies=[Depends(_auth)])
def cerrar_todo():
    with _db() as con:
        set_control(con, "paused", True)
        set_control(con, "cerrar_todo", True)
        return get_control(con)