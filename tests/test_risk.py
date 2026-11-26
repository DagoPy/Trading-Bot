import pytest

from bot.risk.manager import RiskState, evaluar_entrada, salida_forzada


def test_entrada_aprobada_con_tope_de_posicion():
    a = evaluar_entrada(0.6, 100.0, 0.01, RiskState(equity=1000))
    assert a.approved
    assert a.notional == 250.0  # tope del 25%
    assert a.stop == pytest.approx(98.0)
    assert a.take_profit == pytest.approx(103.0)


def test_tamano_por_riesgo_cuando_es_menor_al_tope():
    a = evaluar_entrada(0.6, 100.0, 0.05, RiskState(equity=1000))
    assert a.approved and a.notional == 100.0  # 1000*0.01/0.10


def test_rechaza_kill_switch():
    assert not evaluar_entrada(0.9, 100.0, 0.01, RiskState(equity=1000, kill_switch=True)).approved


def test_rechaza_confianza_baja():
    assert not evaluar_entrada(0.3, 100.0, 0.01, RiskState(equity=1000)).approved


def test_rechaza_perdida_diaria():
    assert not evaluar_entrada(0.9, 100.0, 0.01, RiskState(equity=1000, pnl_dia=-30)).approved


def test_rechaza_maximo_de_operaciones():
    assert not evaluar_entrada(0.9, 100.0, 0.01, RiskState(equity=1000, trades_hoy=4)).approved


def test_rechaza_en_enfriamiento():
    assert not evaluar_entrada(0.9, 100.0, 0.01, RiskState(equity=1000, velas_desde_perdida=1)).approved


def test_rechaza_monto_menor_al_minimo():
    assert not evaluar_entrada(0.9, 100.0, 0.01, RiskState(equity=10)).approved


def test_rechaza_sin_atr():
    assert not evaluar_entrada(0.9, 100.0, None, RiskState(equity=1000)).approved


def test_salida_stop_take_profit_y_ninguna():
    assert salida_forzada(98, 103, low=97.5, high=100) == ("stop_loss", 98)
    assert salida_forzada(98, 103, low=99, high=104) == ("take_profit", 103)
    assert salida_forzada(98, 103, low=99, high=101) is None


def test_stop_gana_si_ambos_se_tocan():
    assert salida_forzada(98, 103, low=97, high=104)[0] == "stop_loss"