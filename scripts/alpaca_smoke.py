from bot.alpaca_client import get_trading_client
from bot.data.store import connect, load_ohlcv
from bot.execution.alpaca_paper import AlpacaPaperExecutor

c = get_trading_client()
ex = AlpacaPaperExecutor(c, 1000.0)  # sin con: no escribe en tu SQLite
precio = float(load_ohlcv(connect(), "BTC/USD", "1h")["close"].iloc[-1])

print("avisos previos:", ex.reconciliar())
pos = ex.abrir("BTC/USD", precio, 10.0, precio * 0.98, precio * 1.03, ts=0)
print("abrir ->", pos)
t = ex.cerrar("BTC/USD", precio, ts=1, motivo="smoke")
print("cerrar ->", t)
print("avisos finales:", ex.reconciliar())