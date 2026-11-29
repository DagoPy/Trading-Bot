import logging
import math
import time

from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from bot.config import FEE_RATE
from bot.execution.paper import PaperExecutor, Position

log = logging.getLogger("bot")


def _valor(x):
    return getattr(x, "value", x)


def _sin_barra(symbol):
    return symbol.replace("/", "")


class AlpacaPaperExecutor(PaperExecutor):
    """Envía las órdenes al paper trading de Alpaca. El bot maneja un capital virtual propio
    (start_equity), independiente del saldo de la cuenta. Las comisiones son estimadas."""

    def __init__(self, client, start_equity=1000.0, fee_rate=FEE_RATE, con=None,
                 timeout=30.0, espera=1.0):
        super().__init__(start_equity, fee_rate, 0.0, con)  # slippage real: viene en el fill
        self.client, self.timeout, self.espera = client, timeout, espera

    def _enviar(self, req):
        """Envía la orden y espera el llenado. Devuelve la orden llena (o parcial) o None."""
        try:
            orden = self.client.submit_order(req)
        except Exception:
            log.exception("Alpaca rechazó la orden")
            return None
        fin = time.monotonic() + self.timeout
        while True:
            o = self.client.get_order_by_id(orden.id)
            if str(_valor(o.status)) == "filled":
                return o
            if time.monotonic() >= fin:
                break
            time.sleep(self.espera)
        try:
            self.client.cancel_order_by_id(orden.id)
        except Exception:
            log.warning("no se pudo cancelar la orden %s (¿ya llena?)", orden.id)
        o = self.client.get_order_by_id(orden.id)
        return o if float(o.filled_qty or 0) > 0 else None

    def _qty_disponible(self, symbol, qty_local):
        try:
            p = self.client.get_open_position(_sin_barra(symbol))
            real = float(getattr(p, "qty_available", None) or p.qty)
        except Exception:
            return 0.0
        if abs(real - qty_local) <= 0.002 * real:  # diferencia de redondeo: vender todo
            return real
        return math.floor(min(qty_local, real) * 1e9) / 1e9

    def abrir(self, symbol, precio, notional, stop, take_profit, ts):
        if symbol in self.positions or self.cash < notional:
            return None
        o = self._enviar(MarketOrderRequest(symbol=symbol, notional=round(notional, 2),
                                            side=OrderSide.BUY, time_in_force=TimeInForce.GTC))
        if o is None:
            return None
        bruta, fill = float(o.filled_qty), float(o.filled_avg_price)
        gasto = bruta * fill                   # lo que realmente salió del efectivo
        qty = bruta * (1 - self.fee_rate)      # Alpaca descuenta la comisión del activo recibido
        pos = Position(symbol, qty, fill, gasto - qty * fill, stop, take_profit, ts)
        self.cash -= gasto
        self.positions[symbol] = pos
        self._guardar()
        return pos

    def cerrar(self, symbol, precio, ts, motivo, con_slippage=True):
        pos = self.positions.get(symbol)
        if pos is None:
            return None
        qty = self._qty_disponible(symbol, pos.qty)
        if qty <= 0:
            log.warning("%s: sin cantidad disponible en Alpaca; la posición local queda abierta", symbol)
            return None
        o = self._enviar(MarketOrderRequest(symbol=symbol, qty=qty, side=OrderSide.SELL,
                                            time_in_force=TimeInForce.GTC))
        if o is None:
            return None
        pos.qty = float(o.filled_qty)
        return super().cerrar(symbol, float(o.filled_avg_price), ts, motivo, con_slippage=False)

    def reconciliar(self):
        """Compara posiciones locales con las de Alpaca. Devuelve avisos; no corrige nada."""
        remotas = {p.symbol for p in self.client.get_all_positions()}
        locales = {_sin_barra(s) for s in self.positions}
        avisos = [f"{s}: posición local sin contraparte en Alpaca" for s in sorted(locales - remotas)]
        avisos += [f"{s}: posición en Alpaca no registrada localmente" for s in sorted(remotas - locales)]
        return avisos