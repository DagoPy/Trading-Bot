from bot.config import OLLAMA_MODEL, SYMBOLS, TIMEFRAME
from bot.data.store import connect, load_ohlcv, save_decision
from bot.features.indicators import add_indicators, snapshot
from bot.llm.decision import decidir

con = connect()
for s in SYMBOLS:
    df = add_indicators(load_ohlcv(con, s, TIMEFRAME))
    snap = snapshot(df)
    d, meta = decidir(snap, {"abierta": False})
    print(f"{s}: {d.action} (conf {d.confidence}) | {d.reason} | {meta['latency_s']}s | error={meta['error']}")
    save_decision(con, s, TIMEFRAME, int(df.index[-1].timestamp() * 1000), OLLAMA_MODEL, d, meta)