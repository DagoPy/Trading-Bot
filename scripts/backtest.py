import argparse

import pandas as pd

from bot.backtest import backtest, buy_and_hold, con_cache, decidir_regla
from bot.config import BROKER, FEE_RATE, SYMBOLS, TIMEFRAME
from bot.data.store import connect, load_ohlcv
from bot.features.indicators import add_indicators
from bot.llm.decision import decidir

ap = argparse.ArgumentParser()
ap.add_argument("--symbol", default=SYMBOLS[0])
ap.add_argument("--velas", type=int, default=336, help="336 velas de 1h = 14 días")
ap.add_argument("--salto", type=int, default=0, help="velas a retroceder desde el final")
args = ap.parse_args()

con = connect()
df = add_indicators(load_ohlcv(con, args.symbol, TIMEFRAME))
if args.salto:
    df = df.iloc[: len(df) - args.salto]
n = min(args.velas, len(df) - 60)
print(f"broker: {BROKER} | comisión por lado: {FEE_RATE*100:.2f}%")
print(f"{args.symbol} | {n} velas | {df.index[-n]} -> {df.index[-1]}")

filas = {}
for nombre, fn in [("regla (sin LLM)", decidir_regla), ("gemma", con_cache(decidir, con))]:
    progreso = (lambda k, t: print(f"  gemma {k}/{t}", flush=True) if k % 50 == 0 else None)
    r = backtest(df, args.symbol, fn, n, TIMEFRAME, on_step=progreso if nombre == "gemma" else None)
    filas[nombre] = {**r["metricas"], **{f"n_{k}": v for k, v in r["decisiones"].items()}}
filas["comprar y mantener"] = buy_and_hold(df, n)

print()
print(pd.DataFrame(filas).T.to_string())

print()
for nombre in ["regla (sin LLM)", "gemma"]:
    a, ops = filas[nombre]["aciertos_%"], filas[nombre]["operaciones"]
    veredicto = "sin operaciones, no medible" if a is None else ("cumple" if a >= 20 else "NO cumple")
    print(f"{nombre}: aciertos {a}% sobre {ops} operaciones -> {veredicto} el 20%")