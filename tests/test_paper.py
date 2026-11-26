import pytest

from bot.data.store import connect
from bot.execution.paper import PaperExecutor


def _ex(**kw):
    return PaperExecutor(1000.0, fee_rate=0.001, slippage=0.001, **kw)


def test_abrir_descuenta_notional_y_comision():
    ex = _ex()
    pos = ex.abrir("BTC/USDT", 100.0, 200.0, 98.0, 103.0, ts=1)
    assert pos.entry_price == pytest.approx(100.1)
    assert ex.cash == pytest.approx(1000 - 200 - 0.2)


def test_cerrar_con_ganancia_es_consistente():
    ex = _ex()
    ex.abrir("BTC/USDT", 100.0, 200.0, 98.0, 103.0, ts=1)
    t = ex.cerrar("BTC/USDT", 110.0, ts=2, motivo="signal")
    assert t["pnl"] > 0
    assert ex.cash == pytest.approx(1000 + t["pnl"])
    assert "BTC/USDT" not in ex.positions


def test_mismo_precio_pierde_por_costos():
    ex = _ex()
    ex.abrir("BTC/USDT", 100.0, 200.0, 98.0, 103.0, ts=1)
    assert ex.cerrar("BTC/USDT", 100.0, ts=2, motivo="signal")["pnl"] < 0


def test_no_abre_dos_veces_el_mismo_simbolo():
    ex = _ex()
    assert ex.abrir("BTC/USDT", 100.0, 100.0, 98.0, 103.0, ts=1)
    assert ex.abrir("BTC/USDT", 100.0, 100.0, 98.0, 103.0, ts=2) is None


def test_no_abre_sin_efectivo():
    assert _ex().abrir("BTC/USDT", 100.0, 2000.0, 98.0, 103.0, ts=1) is None


def test_stop_loss_paga_slippage():
    ex = _ex()
    ex.abrir("BTC/USDT", 100.0, 200.0, 98.0, 103.0, ts=1)
    t = ex.revisar_salida("BTC/USDT", low=97.0, high=100.0, ts=2)
    assert t["reason"] == "stop_loss"
    assert t["exit_price"] == pytest.approx(98.0 * 0.999)


def test_take_profit_sin_slippage():
    ex = _ex()
    ex.abrir("BTC/USDT", 100.0, 200.0, 98.0, 103.0, ts=1)
    t = ex.revisar_salida("BTC/USDT", low=99.0, high=104.0, ts=2)
    assert t["reason"] == "take_profit"
    assert t["exit_price"] == pytest.approx(103.0)


def test_equity_incluye_posicion_abierta():
    ex = _ex()
    pos = ex.abrir("BTC/USDT", 100.0, 200.0, 98.0, 103.0, ts=1)
    assert ex.equity({"BTC/USDT": 110.0}) == pytest.approx(ex.cash + pos.qty * 110.0)


def test_persistencia_en_sqlite(tmp_path):
    con = connect(tmp_path / "t.db")
    ex = _ex(con=con)
    ex.abrir("BTC/USDT", 100.0, 200.0, 98.0, 103.0, ts=1)

    ex2 = _ex(con=con)
    ex2.cargar()
    assert "BTC/USDT" in ex2.positions
    assert ex2.cash == pytest.approx(ex.cash)

    ex2.cerrar("BTC/USDT", 105.0, ts=2, motivo="signal")
    assert con.execute("SELECT COUNT(*) FROM paper_trades").fetchone()[0] == 1