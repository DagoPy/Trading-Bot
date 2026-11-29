import argparse
import logging
import time
from pathlib import Path

import ccxt

from bot.config import BROKER, FEE_RATE, MODE, SYMBOLS, TIMEFRAME
from bot.data.store import connect, get_control
from bot.execution.paper import PaperExecutor
from bot.runner import atender_cierre, run_once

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
    ultimo_cierre = 0.0

    def atender():
        """Atiende un 'cerrar todo' pendiente; si falla, reintenta como máximo cada 60 s."""
        nonlocal ultimo_cierre
        if not get_control(con)["cerrar_todo"] or time.time() - ultimo_cierre < 60:
            return
        ultimo_cierre = time.time()
        try:
            for e in atender_cierre(con, ex, SYMBOLS, TIMEFRAME):
                log.info(e)
        except Exception:
            log.exception("error al atender el cierre manual")

    while True:
        atender()
        try:
            pausado = get_control(con)["paused"]
            if pausado:
                log.info("PAUSADO: no se abrirán entradas nuevas")
            for e in run_once(con, ex, SYMBOLS, TIMEFRAME, kill_switch=pausado):
                log.info(e)
        except Exception:
            log.exception("error en el ciclo; se reintenta en la siguiente vela")
        if args.once:
            break
        proximo = (int(time.time() // tf_s) + 1) * tf_s + 30  # cierre de vela + 30 s
        while time.time() < proximo:
            time.sleep(min(5.0, max(0.0, proximo - time.time())))
            atender()


if __name__ == "__main__":
    main()