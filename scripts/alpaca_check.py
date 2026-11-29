from bot.alpaca_client import get_trading_client

c = get_trading_client()
a = c.get_account()
print("estado:", a.status)
print("cash:", a.cash, "| equity:", a.equity, "| buying_power:", a.buying_power)
print("crypto_status:", getattr(a, "crypto_status", "n/d"))

for s in ["BTC/USD", "ETH/USD"]:
    asset = c.get_asset(s)
    print(s, "-> tradable:", asset.tradable, "| fraccionable:", getattr(asset, "fractionable", "n/d"))