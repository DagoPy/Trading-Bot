import math
from collections import Counter
from datetime import datetime, timezone

from bot.data.store import connect


def wilson(g, n, z=1.96):
    p = g / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - m), 1), round(100 * (c + m), 1)


con = connect()
rows = con.execute("SELECT symbol, ts_entrada, ts_salida, pnl, pnl_pct, fees, reason "
                   "FROM paper_trades ORDER BY ts_salida").fetchall()
if not rows:
    raise SystemExit("Aún no hay operaciones cerradas.")

n = len(rows)
g = sum(r[3] > 0 for r in rows)
ganancias = sum(r[3] for r in rows if r[3] > 0)
perdidas = -sum(r[3] for r in rows if r[3] < 0)
lo, hi = wilson(g, n)
f = lambda ms: datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")

print(f"periodo: {f(rows[0][1])} -> {f(rows[-1][2])}")
print(f"operaciones cerradas: {n} | ganadoras (netas de comisión): {g}")
print(f"ACIERTOS: {100 * g / n:.1f}% (IC95% {lo}-{hi}%) -> {'cumple' if g / n >= 0.20 else 'NO cumple'} el 20%")
print(f"pnl neto: {sum(r[3] for r in rows):.2f} USD | comisiones: {sum(r[5] for r in rows):.2f} USD | "
      f"profit factor: {round(ganancias / perdidas, 2) if perdidas else None}")
print("salidas:", dict(Counter(r[6] for r in rows)))
for s in sorted({r[0] for r in rows}):
    rs = [r for r in rows if r[0] == s]
    print(f"  {s}: {len(rs)} ops, {sum(r[3] > 0 for r in rs)} ganadoras, pnl {sum(r[3] for r in rs):.2f} USD")