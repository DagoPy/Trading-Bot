import os

from alpaca.trading.client import TradingClient

from bot.config import ALPACA_KEY, ALPACA_SECRET

PAPER = True  # fijo en código: este proyecto NUNCA opera con dinero real


def validar_paper(base_url=None):
    """Aborta si alguien configuró un endpoint que no sea de paper."""
    url = base_url if base_url is not None else os.getenv("APCA_API_BASE_URL", "")
    if url and "paper" not in url:
        raise RuntimeError(f"Endpoint no permitido (no es paper): {url}")


def get_trading_client():
    validar_paper()
    if not ALPACA_KEY or not ALPACA_SECRET:
        raise RuntimeError("Faltan APCA_API_KEY_ID / APCA_API_SECRET_KEY en .env")
    return TradingClient(ALPACA_KEY, ALPACA_SECRET, paper=PAPER)