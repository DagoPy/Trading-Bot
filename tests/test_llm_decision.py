from types import SimpleNamespace

from bot.features.indicators import interpretar
from bot.llm.decision import decidir

SNAP = {"hora": "2026-11-24T20:00:00+00:00", "precio": 100.0, "indicadores": {"rsi14": 55.0}, "ultimas_velas": []}
SIN_POS = {"abierta": False}
CON_POS = {"abierta": True, "precio_entrada": 98.0, "pnl_pct": 2.0}


class FakeClient:
    def __init__(self, content=None, exc=None):
        self.content, self.exc = content, exc

    def chat(self, **kwargs):
        if self.exc:
            raise self.exc
        return SimpleNamespace(message=SimpleNamespace(content=self.content))


def test_respuesta_valida():
    c = FakeClient('{"action":"BUY","confidence":0.7,"reason":"RSI neutro y MACD al alza"}')
    d, meta = decidir(SNAP, SIN_POS, client=c, model="x")
    assert d.action == "BUY" and meta["error"] is None


def test_json_invalido_da_hold():
    d, meta = decidir(SNAP, SIN_POS, client=FakeClient("esto no es json"), model="x")
    assert d.action == "HOLD" and meta["error"] is not None


def test_excepcion_da_hold():
    d, _ = decidir(SNAP, SIN_POS, client=FakeClient(exc=TimeoutError("timeout")), model="x")
    assert d.action == "HOLD"


def test_sell_sin_posicion_da_hold():
    c = FakeClient('{"action":"SELL","confidence":0.9,"reason":"x"}')
    d, _ = decidir(SNAP, SIN_POS, client=c, model="x")
    assert d.action == "HOLD"


def test_buy_con_posicion_da_hold():
    c = FakeClient('{"action":"BUY","confidence":0.9,"reason":"x"}')
    d, _ = decidir(SNAP, CON_POS, client=c, model="x")
    assert d.action == "HOLD"
    
def test_razon_incoherente_con_rsi_da_hold():
    snap = {**SNAP, "indicadores": {"rsi14": 43.0}}
    c = FakeClient('{"action":"BUY","confidence":0.6,"reason":"El RSI indica sobreventa"}')
    d, _ = decidir(snap, SIN_POS, client=c, model="x")
    assert d.action == "HOLD"


def test_razon_coherente_pasa():
    snap = {**SNAP, "indicadores": {"rsi14": 25.0}}
    c = FakeClient('{"action":"BUY","confidence":0.6,"reason":"RSI en sobreventa"}')
    d, _ = decidir(snap, SIN_POS, client=c, model="x")
    assert d.action == "BUY"


def test_interpretar_rsi():
    assert interpretar({"rsi14": 43.0})["rsi14"] == "neutral"
    assert interpretar({"rsi14": 25.0})["rsi14"] == "sobreventa"