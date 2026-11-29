import logging
from datetime import datetime, timezone

import ccxt
import pandas as pd
import time

from bot.config import OLLAMA_MODEL
from bot.data.source import fetch_candles
from bot.data.store import get_control, load_ohlcv, save_decision, save_ohlcv, set_control
from bot.features.indicators import add_indicators, snapshot
from bot.llm.decision import decidir
from bot.risk.manager import RiskParams, RiskState, evaluar_entrada

log = logging.getLogger("bot")


def _ms(ts):
    return int(ts.timestamp() * 1000)


def _dia(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date()


def actualizar_velas(con, symbol, timeframe, exchange=None):
    """Descarga solo lo nuevo (desde la última vela guardada)."""
    row = con.execute("SELECT MAX(ts) FROM ohlcv WHERE symbol=? AND timeframe=?",
                      (symbol, timeframe)).fetchone()
    if row[0] is None:
        raise ValueError(f"Sin datos para {symbol}: corre scripts/download_data.py primero")
    desde = datetime.fromtimestamp(row[0] / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    df = fetch_candles(symbol, timeframe, desde, exchange=exchange)
    if len(df):
        save_ohlcv(con, symbol, timeframe, df)


def _ya_procesada(con, symbol, timeframe, ts):
    return con.execute("SELECT 1 FROM procesadas WHERE symbol=? AND timeframe=? AND ts_vela=?",
                       (symbol, timeframe, ts)).fetchone() is not None


def _marcar(con, symbol, timeframe, ts):
    with con:
        con.execute("INSERT OR IGNORE INTO procesadas (symbol,timeframe,ts_vela) VALUES (?,?,?)",
                    (symbol, timeframe, ts))


def construir_estado(con, executor, precios, ts_vela, tf_ms, kill_switch=False):
    """Estado de riesgo calculado desde SQLite (sobrevive a reinicios)."""
    hoy = _dia(ts_vela)
    trades = con.execute("SELECT ts_entrada, ts_salida, pnl FROM paper_trades").fetchall()
    cerrados_hoy = [t for t in trades if _dia(t[1]) == hoy]
    abiertas_hoy = [p for p in executor.positions.values() if _dia(p.ts_entrada) == hoy]
    perdidas = [t[1] for t in trades if t[2] < 0]
    velas_desde = int((ts_vela - max(perdidas)) // tf_ms) if perdidas else 999
    return RiskState(equity=executor.equity(precios),
                     trades_hoy=len(cerrados_hoy) + len(abiertas_hoy),
                     pnl_dia=sum(t[2] for t in cerrados_hoy),
                     velas_desde_perdida=velas_desde,
                     kill_switch=kill_switch)


def run_once(con, executor, symbols, timeframe, decidir_fn=decidir, actualizar=True,
             exchange=None, params=RiskParams(), kill_switch=False):
    """Un ciclo completo sobre la última vela cerrada de cada símbolo. Devuelve una lista de eventos."""
    tf_ms = int(ccxt.Exchange.parse_timeframe(timeframe) * 1000)
    if actualizar:
        for s in symbols:
            actualizar_velas(con, s, timeframe, exchange)

    dfs = {s: add_indicators(load_ohlcv(con, s, timeframe)) for s in symbols}
    precios = {s: float(df["close"].iloc[-1]) for s, df in dfs.items()}
    eventos = []

    for s, df in dfs.items():
        ts = _ms(df.index[-1])
        if _ya_procesada(con, s, timeframe, ts):
            continue

        # 1) Stop / take profit sobre las velas posteriores a la entrada
        cerro = False
        pos = executor.positions.get(s)
        if pos:
            desde = pd.Timestamp(pos.ts_entrada, unit="ms", tz="UTC")
            for idx, r in df[df.index > desde].iterrows():
                t = executor.revisar_salida(s, float(r["low"]), float(r["high"]), _ms(idx))
                if t:
                    eventos.append({"symbol": s, "evento": t["reason"], "pnl": round(t["pnl"], 2)})
                    cerro = True
                    break

        # 2) Decisión del LLM (si no se acaba de cerrar por stop/TP)
        if not cerro:
            snap = snapshot(df)
            d, meta = decidir_fn(snap, executor.estado_posicion(s, precios[s]))
            if meta.get("error"):
                log.warning("LLM falló en %s: %s", s, meta["error"])
            save_decision(con, s, timeframe, ts, OLLAMA_MODEL, d, meta)

            if d.action == "BUY":
                estado = construir_estado(con, executor, precios, ts, tf_ms, kill_switch)
                ap = evaluar_entrada(d.confidence, precios[s], snap["indicadores"]["atr14_pct"],
                                     estado, params)
                if ap.approved and executor.abrir(s, precios[s], ap.notional, ap.stop, ap.take_profit, ts):
                    eventos.append({"symbol": s, "evento": "BUY", "notional": ap.notional,
                                    "stop": round(ap.stop, 2), "tp": round(ap.take_profit, 2)})
                else:
                    eventos.append({"symbol": s, "evento": "BUY_rechazado", "motivo": ap.reason})
            elif d.action == "SELL":
                t = executor.cerrar(s, precios[s], ts, "signal")
                if t:
                    eventos.append({"symbol": s, "evento": "SELL", "pnl": round(t["pnl"], 2)})
            else:
                eventos.append({"symbol": s, "evento": "HOLD", "conf": d.confidence})

        _marcar(con, s, timeframe, ts)

    eventos.append({"evento": "resumen", "equity": round(executor.equity(precios), 2),
                    "cash": round(executor.cash, 2), "posiciones": list(executor.positions)})
    return eventos


def atender_cierre(con, executor, symbols, timeframe):
    """Si hay una orden de 'cerrar todo' pendiente, cierra las posiciones y pausa el bot.
    Si alguna venta falla, la orden queda pendiente para reintentar."""
    if not get_control(con)["cerrar_todo"]:
        return []
    eventos, fallos = [], 0
    ahora = int(time.time() * 1000)
    for s in list(executor.positions):
        row = con.execute("SELECT close FROM ohlcv WHERE symbol=? AND timeframe=? ORDER BY ts DESC LIMIT 1",
                          (s, timeframe)).fetchone()
        t = executor.cerrar(s, float(row[0]) if row else 0.0, ahora, "kill_switch")
        if t:
            eventos.append({"symbol": s, "evento": "cierre_manual", "pnl": round(t["pnl"], 2)})
        else:
            fallos += 1
    set_control(con, "paused", True)
    if fallos == 0:
        set_control(con, "cerrar_todo", False)
        eventos.append({"evento": "cierre_manual_completo"})
    else:
        eventos.append({"evento": "cierre_incompleto", "fallos": fallos})
    return eventos