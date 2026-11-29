import hashlib
import json
from datetime import datetime, timezone

import ccxt
import pandas as pd

from bot.config import FEE_RATE, OLLAMA_MODEL
from bot.execution.paper import PaperExecutor
from bot.features.indicators import snapshot
from bot.llm.decision import SYSTEM_PROMPT, Decision
from bot.risk.manager import RiskParams, RiskState, evaluar_entrada

META_VACIA = {"latency_s": 0.0, "error": None, "input_json": "{}"}


def _ms(ts):
    return int(ts.timestamp() * 1000)


def _dia(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date()


def decidir_regla(snap, posicion):
    """Estrategia base SIN LLM, para comparar. Usa las mismas lecturas que ve Gemma."""
    lec = snap["lectura"]
    abierta = bool(posicion.get("abierta"))
    if (not abierta and lec["tendencia"] == "alcista" and lec["precio_vs_ema20"] == "sobre_ema20"
            and lec["macd_hist"] == "alcista" and lec["rsi14"] != "sobrecompra"):
        d = Decision(action="BUY", confidence=0.7, reason="regla: tendencia y macd alcistas")
    elif abierta and (lec["tendencia"] == "bajista"
                      or (lec["precio_vs_ema20"] == "debajo_ema20" and lec["macd_hist"] == "bajista")):
        d = Decision(action="SELL", confidence=0.7, reason="regla: deterioro")
    else:
        d = Decision(action="HOLD", confidence=0.5, reason="regla: sin señal")
    return d, dict(META_VACIA)


def con_cache(decidir_fn, con, model=OLLAMA_MODEL):
    """Envuelve una función de decisión guardando sus respuestas en SQLite. Los errores no se guardan."""
    sello = hashlib.sha256((model + SYSTEM_PROMPT).encode()).hexdigest()[:16]

    def f(snap, posicion):
        entrada = json.dumps({"p": posicion, "m": snap}, sort_keys=True, ensure_ascii=False)
        key = hashlib.sha256((sello + entrada).encode()).hexdigest()
        row = con.execute("SELECT action, confidence, reason FROM backtest_cache WHERE key=?",
                          (key,)).fetchone()
        if row:
            return Decision(action=row[0], confidence=row[1], reason=row[2]), dict(META_VACIA)
        d, meta = decidir_fn(snap, posicion)
        if meta["error"] is None:
            with con:
                con.execute("INSERT OR REPLACE INTO backtest_cache VALUES (?,?,?,?)",
                            (key, d.action, d.confidence, d.reason))
        return d, meta

    return f


def _estado_riesgo(ex, precio, symbol, ts, tf_ms):
    hoy = _dia(ts)
    cerrados_hoy = [t for t in ex.trades if _dia(t["ts_salida"]) == hoy]
    abiertas_hoy = [p for p in ex.positions.values() if _dia(p.ts_entrada) == hoy]
    perdidas = [t["ts_salida"] for t in ex.trades if t["pnl"] < 0]
    velas = int((ts - max(perdidas)) // tf_ms) if perdidas else 999
    return RiskState(equity=ex.equity({symbol: precio}),
                     trades_hoy=len(cerrados_hoy) + len(abiertas_hoy),
                     pnl_dia=sum(t["pnl"] for t in cerrados_hoy),
                     velas_desde_perdida=velas)


def metricas(curva, trades, start_equity):
    s = pd.Series(curva, dtype=float)
    ganancias = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    perdidas = -sum(t["pnl"] for t in trades if t["pnl"] < 0)
    return {
        "retorno_%": round((s.iloc[-1] / start_equity - 1) * 100, 2),
        "max_drawdown_%": round((s / s.cummax() - 1).min() * 100, 2),
        "operaciones": len(trades),
        "aciertos_%": round(100 * sum(t["pnl"] > 0 for t in trades) / len(trades), 1) if trades else None,
        "profit_factor": round(ganancias / perdidas, 2) if perdidas > 0 else None,
        "comisiones": round(sum(t["fees"] for t in trades), 2),
    }


def backtest(df_ind, symbol, decidir_fn, n_velas, timeframe="1h", start_equity=1000.0,
             params=RiskParams(), fee_rate=FEE_RATE, slippage=0.0003, on_step=None):
    """Reproduce las últimas n_velas con el mismo flujo del bot. df_ind ya trae indicadores."""
    tf_ms = int(ccxt.Exchange.parse_timeframe(timeframe) * 1000)
    ex = PaperExecutor(start_equity, fee_rate, slippage)
    inicio = len(df_ind) - n_velas
    curva = []
    decisiones = {"BUY": 0, "SELL": 0, "HOLD": 0}

    for k, i in enumerate(range(inicio, len(df_ind)), start=1):
        fila = df_ind.iloc[i]
        ts = _ms(df_ind.index[i])
        precio = float(fila["close"])

        cerro = False
        pos = ex.positions.get(symbol)
        if pos and pos.ts_entrada < ts:
            cerro = ex.revisar_salida(symbol, float(fila["low"]), float(fila["high"]), ts) is not None

        if not cerro:
            snap = snapshot(df_ind.iloc[: i + 1])
            d, _ = decidir_fn(snap, ex.estado_posicion(symbol, precio))
            decisiones[d.action] += 1
            if d.action == "BUY":
                estado = _estado_riesgo(ex, precio, symbol, ts, tf_ms)
                ap = evaluar_entrada(d.confidence, precio, snap["indicadores"]["atr14_pct"],
                                     estado, params)
                if ap.approved:
                    ex.abrir(symbol, precio, ap.notional, ap.stop, ap.take_profit, ts)
            elif d.action == "SELL":
                ex.cerrar(symbol, precio, ts, "signal")

        curva.append(ex.equity({symbol: precio}))
        if on_step:
            on_step(k, n_velas)

    return {"metricas": metricas(curva, ex.trades, start_equity),
            "decisiones": decisiones, "trades": ex.trades, "curva": curva}


def buy_and_hold(df, n_velas, start_equity=1000.0, fee_rate=FEE_RATE, slippage=0.0003):
    """Referencia: comprar al inicio y mantener, pagando comisión y slippage en ambos lados."""
    precios = df["close"].iloc[-n_velas:].astype(float)
    entrada = precios.iloc[0] * (1 + slippage)
    qty = (start_equity / (1 + fee_rate)) / entrada
    curva = (qty * precios).tolist()
    curva[-1] = qty * precios.iloc[-1] * (1 - slippage) * (1 - fee_rate)
    return metricas(curva, [], start_equity)