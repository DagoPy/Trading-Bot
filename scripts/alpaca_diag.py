import sys
import time

from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from bot.alpaca_client import get_trading_client
from bot.execution.alpaca_paper import AlpacaPaperExecutor

SYM = sys.argv[1] if len(sys.argv) > 1 else "BTC/USD"
MONTO = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0


def campos(obj, nombres):
    return {n: getattr(obj, n, None) for n in nombres}


c = get_trading_client()
ex = AlpacaPaperExecutor(c, 1000.0)  # sin SQLite
sin_barra = SYM.replace("/", "")

cash0 = float(c.get_account().cash)
print(f"cash inicial: {cash0:.4f}")

o = ex._enviar(MarketOrderRequest(symbol=SYM, notional=MONTO, side=OrderSide.BUY,
                                  time_in_force=TimeInForce.GTC))
print("\nORDEN DE COMPRA:", campos(o, ["status", "notional", "qty", "filled_qty", "filled_avg_price"]))
time.sleep(3)
p = c.get_open_position(sin_barra)
print("POSICION:", campos(p, ["qty", "qty_available", "avg_entry_price", "cost_basis",
                              "market_value", "current_price"]))
cash1 = float(c.get_account().cash)
print(f"cash tras comprar: {cash1:.4f} (gastado {cash0 - cash1:.4f})")

qty = float(getattr(p, "qty_available", None) or p.qty)
o2 = ex._enviar(MarketOrderRequest(symbol=SYM, qty=qty, side=OrderSide.SELL,
                                   time_in_force=TimeInForce.GTC))
print("\nORDEN DE VENTA:", campos(o2, ["status", "qty", "filled_qty", "filled_avg_price"]))
time.sleep(3)
cash2 = float(c.get_account().cash)
print(f"cash final: {cash2:.4f}")
costo = cash0 - cash2
print(f"\nCOSTO REAL DE LA IDA Y VUELTA: {costo:.4f} USD = {100 * costo / MONTO:.2f}% de {MONTO} USD")
print("posiciones restantes:", ex.reconciliar())