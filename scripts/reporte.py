from datetime import datetime, timezone

from bot.data.store import connect
from bot.stats import resumen

con = connect()
cols = ["symbol", "ts_entrada", "ts_salida", "pnl", "pnl_pct", "fees", "reason"]
rows = [dict(zip(cols, r)) for r in con.execute(
    f"SELECT {','.join(cols)} FROM paper_trades ORDER BY ts_salida").fetchall()]
if not rows:
    raise SystemExit("Aún no hay operaciones cerradas.")

r = resumen(rows)
f = lambda ms: datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
print(f"periodo: {f(rows[0]['ts_entrada'])} -> {f(rows[-1]['ts_salida'])}")
print(f"operaciones cerradas: {r['operaciones']} | ganadoras (netas de comisión): {r['ganadoras']}")
print(f"ACIERTOS: {r['aciertos_pct']}% (IC95% {r['ic95'][0]}-{r['ic95'][1]}%) -> "
      f"{'cumple' if r['cumple_20'] else 'NO cumple'} el 20%")
print(f"pnl neto: {r['pnl_neto']} USD | comisiones: {r['comisiones']} USD | profit factor: {r['profit_factor']}")
print("salidas:", r["salidas"])
for s, v in r["por_simbolo"].items():
    print(f"  {s}: {v['operaciones']} ops, {v['ganadoras']} ganadoras, pnl {v['pnl']} USD")