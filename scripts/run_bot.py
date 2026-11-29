import argparse
import logging
import time

import ccxt

from pathlib import Path
from bot.config import BROKER, FEE_RATE, MODE, SYMBOLS, TIMEFRAME
from bot.data.store import connect
from bot.execution.paper import PaperExecutor
from bot.runner import run_once

Path("logs").mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(), logging.FileHandler("logs/bot.log", encoding="utf-8")])
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="un solo ciclo y salir")
    ap.add_argument("--ejecutor", choices=["local", "alpaca"], default="local",
                    help="local = simulador propio; alpaca = órdenes al paper de Alpaca")
    args = ap.parse_args()

    if MODE != "paper":
        raise SystemExit("Solo MODE=paper está implementado.")
    if args.ejecutor == "alpaca" and BROKER != "alpaca":
        raise SystemExit("--ejecutor alpaca requiere BROKER=alpaca en .env (datos y órdenes del mismo broker).")

    con = connect()
    if args.ejecutor == "alpaca":
        from bot.alpaca_client import get_trading_client
        from bot.execution.alpaca_paper import AlpacaPaperExecutor
        ex = AlpacaPaperExecutor(get_trading_client(), 1000.0, con=con)
    else:
        ex = PaperExecutor(1000.0, fee_rate=FEE_RATE, con=con)

    ex.cargar()  # recupera efectivo y posiciones si ya había estado guardado
    if args.ejecutor == "alpaca":
        for aviso in ex.reconciliar():
            log.warning("reconciliación: %s", aviso)
    log.info("ejecutor: %s | símbolos: %s | timeframe: %s", args.ejecutor, SYMBOLS, TIMEFRAME)

    tf_s = ccxt.Exchange.parse_timeframe(TIMEFRAME)
    while True:
        try:
            for e in run_once(con, ex, SYMBOLS, TIMEFRAME):
                log.info(e)
        except Exception:
            log.exception("error en el ciclo; se reintenta en la siguiente vela")
        if args.once:
            break
        ahora = time.time()
        time.sleep(max(1, (int(ahora // tf_s) + 1) * tf_s + 30 - ahora))  # cierre de vela + 30 s


if __name__ == "__main__":
    main()