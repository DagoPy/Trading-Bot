import pytest

from bot.alpaca_client import PAPER, validar_paper


def test_paper_fijo():
    assert PAPER is True


def test_acepta_endpoint_paper():
    validar_paper("https://paper-api.alpaca.markets")


def test_rechaza_endpoint_live():
    with pytest.raises(RuntimeError):
        validar_paper("https://api.alpaca.markets")