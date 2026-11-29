from types import SimpleNamespace

import pytest
from alpaca.trading.enums import OrderSide

from bot.data.store import connect
from bot.execution.alpaca_paper import AlpacaPaperExecutor

SYM = "BTC/USD"


class FakeTrading:
    """Imita lo medido en Alpaca paper: filled_qty bruto, posición neta de comisión,
    y una orden notional que invierte ~98.08% del monto pedido."""

    def __init__(self, llena=True, precio=100.0, fee=0.0025, inv=0.9808):
        self.llena, self.precio, self.fee, self.inv = llena, precio, fee, inv
        self.enviadas, self.canceladas, self.ordenes, self.pos = [], [], {}, {}

    def submit_order(self, req):
        oid = str(len(self.ordenes) + 1)
        if self.llena:
            sym = req.symbol.replace("/", "")
            if req.side == OrderSide.BUY:
                bruta = float(req.notional) * self.inv / self.precio
                self.pos[sym] = self.pos.get(sym, 0.0) + bruta * (1 - self.fee)
                qty = bruta
            else:
                qty = float(req.qty)
                self.pos[sym] = self.pos.get(sym, 0.0) - qty
            o = SimpleNamespace(id=oid, status="filled", filled_qty=str(qty),
                                filled_avg_price=str(self.precio))
        else:
            o = SimpleNamespace(id=oid, status="new", filled_qty="0", filled_avg_price=None)
        self.ordenes[oid] = o
        self.enviadas.append(req)
        return o

    def get_order_by_id(self, oid):
        return self.ordenes[oid]

    def cancel_order_by_id(self, oid):
        self.canceladas.append(oid)

    def get_open_position(self, sym):
        q = self.pos.get(sym, 0.0)
        if q <= 0:
            raise Exception("position does not exist")
        return SimpleNamespace(symbol=sym, qty=str(q), qty_available=str(q))

    def get_all_positions(self):
        return [SimpleNamespace(symbol=s, qty=str(q)) for s, q in self.pos.items() if q > 1e-12]


def _ex(client=None, con=None):
    c = client or FakeTrading()
    return AlpacaPaperExecutor(c, 1000.0, fee_rate=0.0025, con=con, timeout=0, espera=0), c


def test_abrir_contabiliza_lo_realmente_gastado():
    ex, c = _ex()
    pos = ex.abrir(SYM, 100.0, 250.0, 98.0, 103.0, ts=1)
    assert pos is not None
    assert c.enviadas[0].side == OrderSide.BUY and float(c.enviadas[0].notional) == 250.0
    assert pos.entry_price == pytest.approx(100.0)
    assert pos.qty == pytest.approx(2.452 * 0.9975)      # neta de comisión
    assert ex.cash == pytest.approx(1000.0 - 245.2)      # gasto real, no los 250 pedidos


def test_cerrar_vende_todo_y_registra_trade(tmp_path):
    con = connect(tmp_path / "t.db")
    ex, c = _ex(con=con)
    ex.abrir(SYM, 100.0, 250.0, 98.0, 103.0, ts=1)
    t = ex.cerrar(SYM, 100.0, ts=2, motivo="signal")
    assert t is not None and t["pnl"] < 0                 # mismo precio: solo costos
    assert c.enviadas[1].side == OrderSide.SELL
    assert abs(c.pos["BTCUSD"]) < 1e-12                   # sin residuo en la cuenta
    assert SYM not in ex.positions
    assert con.execute("SELECT COUNT(*) FROM paper_trades").fetchone()[0] == 1


def test_pnl_ida_y_vuelta_coincide_con_el_costo_real():
    ex, _ = _ex()
    ex.abrir(SYM, 100.0, 250.0, 98.0, 103.0, ts=1)
    t = ex.cerrar(SYM, 100.0, ts=2, motivo="signal")
    assert -0.55 < t["pnl_pct"] < -0.45                   # ~0.5% de comisiones, sin slippage


def test_orden_sin_llenar_se_cancela():
    ex, c = _ex(FakeTrading(llena=False))
    assert ex.abrir(SYM, 100.0, 250.0, 98.0, 103.0, ts=1) is None
    assert c.canceladas == ["1"]
    assert not ex.positions and ex.cash == 1000.0


def test_no_abre_dos_veces():
    ex, c = _ex()
    assert ex.abrir(SYM, 100.0, 100.0, 98.0, 103.0, ts=1)
    assert ex.abrir(SYM, 100.0, 100.0, 98.0, 103.0, ts=2) is None
    assert len(c.enviadas) == 1


def test_reconciliar_detecta_diferencias():
    ex, c = _ex()
    assert ex.reconciliar() == []
    ex.abrir(SYM, 100.0, 250.0, 98.0, 103.0, ts=1)
    assert ex.reconciliar() == []
    c.pos["BTCUSD"] = 0.0  # alguien cerró la posición en Alpaca
    assert len(ex.reconciliar()) == 1
    c.pos["ETHUSD"] = 1.0
    assert len(ex.reconciliar()) == 2