import math
from collections import Counter


def wilson(g, n, z=1.96):
    """Intervalo de confianza (95%) de una proporción, en porcentaje."""
    p = g / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - m), 1), round(100 * (c + m), 1)


def resumen(trades):
    """trades: lista de dicts con symbol, pnl, fees y reason."""
    n = len(trades)
    if n == 0:
        return {"operaciones": 0}
    g = sum(t["pnl"] > 0 for t in trades)
    ganancias = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    perdidas = -sum(t["pnl"] for t in trades if t["pnl"] < 0)
    lo, hi = wilson(g, n)
    por_simbolo = {}
    for s in sorted({t["symbol"] for t in trades}):
        ts = [t for t in trades if t["symbol"] == s]
        por_simbolo[s] = {"operaciones": len(ts), "ganadoras": sum(t["pnl"] > 0 for t in ts),
                          "pnl": round(sum(t["pnl"] for t in ts), 2)}
    return {
        "operaciones": n,
        "ganadoras": g,
        "aciertos_pct": round(100 * g / n, 1),
        "ic95": [lo, hi],
        "cumple_20": g / n >= 0.20,
        "pnl_neto": round(sum(t["pnl"] for t in trades), 2),
        "comisiones": round(sum(t["fees"] for t in trades), 2),
        "profit_factor": round(ganancias / perdidas, 2) if perdidas else None,
        "salidas": dict(Counter(t["reason"] for t in trades)),
        "por_simbolo": por_simbolo,
    }