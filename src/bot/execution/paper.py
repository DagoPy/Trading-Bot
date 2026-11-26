import json
from dataclasses import asdict, dataclass

from bot.risk.manager import salida_forzada


@dataclass
class Position:
    symbol: str
    qty: float
    entry_price: float   # precio de llenado (con slippage)
    entry_fee: float
    stop: float
    take_profit: float
    ts_entrada: int


class PaperExecutor:
    """Simulador spot, solo largos. fee_rate y slippage son supuestos: verifica la comisión vigente en MEXC."""

    def __init__(self, start_equity=1000.0, fee_rate=0.0005, slippage=0.0003, con=None):
        self.start_equity = start_equity
        self.cash = start_equity
        self.fee_rate, self.slippage = fee_rate, slippage
        self.positions: dict[str, Position] = {}
        self.trades: list[dict] = []
        self.con = con

    def abrir(self, symbol, precio, notional, stop, take_profit, ts):
        if symbol in self.positions:
            return None
        fee = notional * self.fee_rate
        if self.cash < notional + fee:
            return None
        fill = precio * (1 + self.slippage)
        pos = Position(symbol, notional / fill, fill, fee, stop, take_profit, ts)
        self.cash -= notional + fee
        self.positions[symbol] = pos
        self._guardar()
        return pos

    def cerrar(self, symbol, precio, ts, motivo, con_slippage=True):
        pos = self.positions.pop(symbol, None)
        if pos is None:
            return None
        fill = precio * (1 - self.slippage) if con_slippage else precio
        bruto = pos.qty * fill
        fee_out = bruto * self.fee_rate
        self.cash += bruto - fee_out
        costo = pos.qty * pos.entry_price + pos.entry_fee
        pnl = bruto - fee_out - costo
        trade = {"symbol": symbol, "ts_entrada": pos.ts_entrada, "ts_salida": ts,
                 "qty": pos.qty, "entry_price": pos.entry_price, "exit_price": fill,
                 "pnl": pnl, "pnl_pct": pnl / costo * 100,
                 "fees": pos.entry_fee + fee_out, "reason": motivo}
        self.trades.append(trade)
        self._guardar(trade)
        return trade

    def revisar_salida(self, symbol, low, high, ts):
        """Stop/TP contra una vela. El stop paga slippage; el take profit (orden límite) no."""
        pos = self.positions.get(symbol)
        if pos is None:
            return None
        r = salida_forzada(pos.stop, pos.take_profit, low, high)
        if r is None:
            return None
        motivo, nivel = r
        return self.cerrar(symbol, nivel, ts, motivo, con_slippage=(motivo == "stop_loss"))

    def equity(self, precios):
        return self.cash + sum(p.qty * precios[s] for s, p in self.positions.items())

    def estado_posicion(self, symbol, precio):
        """Formato que recibe el LLM."""
        pos = self.positions.get(symbol)
        if pos is None:
            return {"abierta": False}
        return {"abierta": True, "precio_entrada": round(pos.entry_price, 4),
                "pnl_pct": round((precio / pos.entry_price - 1) * 100, 2)}

    # --- persistencia ---
    def _guardar(self, trade=None):
        if self.con is None:
            return
        estado = {"cash": self.cash, "positions": {k: asdict(v) for k, v in self.positions.items()}}
        with self.con:
            self.con.execute(
                "INSERT INTO paper_state (id, state_json) VALUES (1, ?) "
                "ON CONFLICT(id) DO UPDATE SET state_json=excluded.state_json",
                (json.dumps(estado),))
            if trade:
                self.con.execute(
                    "INSERT INTO paper_trades (symbol,ts_entrada,ts_salida,qty,entry_price,"
                    "exit_price,pnl,pnl_pct,fees,reason) VALUES (:symbol,:ts_entrada,:ts_salida,"
                    ":qty,:entry_price,:exit_price,:pnl,:pnl_pct,:fees,:reason)", trade)

    def cargar(self):
        row = self.con.execute("SELECT state_json FROM paper_state WHERE id=1").fetchone()
        if row:
            e = json.loads(row[0])
            self.cash = e["cash"]
            self.positions = {k: Position(**v) for k, v in e["positions"].items()}