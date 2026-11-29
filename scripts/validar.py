import argparse
import math
from collections import Counter

import pandas as pd

from bot.backtest import backtest, buy_and_hold, con_cache, decidir_regla
from bot.config import BROKER, FEE_RATE, SYMBOLS, TIMEFRAME
from bot.data.store import connect, load_ohlcv
from bot.features.indicators import add_indicators
from bot.llm.decision import decidir


def wilson(g, n, z=1.96):
    p = g / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - m), 1), round(100 * (c + m), 1)


ap = argparse.ArgumentParser()
ap.add_argument("--ventanas", type=int, default=4, help="ventanas por símbolo")
ap.add_argument("--velas", type=int, default=336)
ap.add_argument("--desde", type=int, default=1008, help="primera ventana: velas a retroceder")
args = ap.parse_args()

con = connect()
datos = {s: add_indicators(load_ohlcv(con, s, TIMEFRAME)) for s in SYMBOLS}
gemma = con_cache(decidir, con)
print(f"broker: {BROKER} | comisión por lado: {FEE_RATE*100:.2f}%")

filas, trades = [], {"regla": [], "gemma": []}
for s, df in datos.items():
    for k in range(args.ventanas):
        d = df.iloc[: len(df) - (args.desde + k * args.velas)]
        n = args.velas
        fila = {"symbol": s, "inicio": d.index[-n].strftime("%Y-%m-%d"),
                "mantener_%": buy_and_hold(d, n)["retorno_%"]}
        for nombre, fn in [("regla", decidir_regla), ("gemma", gemma)]:
            r = backtest(d, s, fn, n, TIMEFRAME)
            trades[nombre] += r["trades"]
            fila[f"{nombre}_ret_%"] = r["metricas"]["retorno_%"]
            fila[f"{nombre}_ops"] = r["metricas"]["operaciones"]
        filas.append(fila)
        print(f"listo: {s} ventana {k + 1}/{args.ventanas} ({fila['inicio']})", flush=True)

print()
print(pd.DataFrame(filas).to_string(index=False))
print()
for nombre, t in trades.items():
    if not t:
        print(f"{nombre}: sin operaciones")
        continue
    g = sum(x["pnl"] > 0 for x in t)
    ganancias = sum(x["pnl"] for x in t if x["pnl"] > 0)
    perdidas = -sum(x["pnl"] for x in t if x["pnl"] < 0)
    pf = round(ganancias / perdidas, 2) if perdidas else None
    lo, hi = wilson(g, len(t))
    print(f"{nombre}: {g}/{len(t)} aciertos = {100 * g / len(t):.1f}% (IC95% {lo}-{hi}%) | "
          f"pnl neto {sum(x['pnl'] for x in t):.2f} USD | profit factor {pf} | "
          f"salidas {dict(Counter(x['reason'] for x in t))}")