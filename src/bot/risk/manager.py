from dataclasses import dataclass


@dataclass(frozen=True)
class RiskParams:
    risk_per_trade: float = 0.01      # arriesgar 1% del equity por operación
    stop_atr_mult: float = 2.0        # stop a 2 ATR bajo la entrada
    tp_atr_mult: float = 3.0          # take profit a 3 ATR sobre la entrada
    max_position_pct: float = 0.25    # una posición nunca pasa de 25% del equity
    max_daily_loss_pct: float = 0.03  # si el día pierde 3%, no se abren más entradas
    max_trades_per_day: int = 4
    cooldown_candles: int = 3         # velas de espera tras una pérdida
    min_confidence: float = 0.5
    min_notional: float = 5.0         # monto mínimo en USDT (verifica el mínimo real de MEXC)


@dataclass
class RiskState:
    equity: float
    trades_hoy: int = 0
    pnl_dia: float = 0.0              # en USDT
    velas_desde_perdida: int = 999
    kill_switch: bool = False


@dataclass
class Approval:
    approved: bool
    reason: str
    notional: float = 0.0
    stop: float | None = None
    take_profit: float | None = None


def evaluar_entrada(confidence, precio, atr_pct, estado, p=RiskParams()):
    if estado.kill_switch:
        return Approval(False, "kill switch activo")
    if confidence < p.min_confidence:
        return Approval(False, "confianza insuficiente")
    if estado.pnl_dia <= -p.max_daily_loss_pct * estado.equity:
        return Approval(False, "límite de pérdida diaria alcanzado")
    if estado.trades_hoy >= p.max_trades_per_day:
        return Approval(False, "máximo de operaciones diarias")
    if estado.velas_desde_perdida < p.cooldown_candles:
        return Approval(False, "en enfriamiento tras pérdida")
    if atr_pct is None or atr_pct <= 0:
        return Approval(False, "ATR no disponible")

    stop_dist = p.stop_atr_mult * atr_pct
    notional = min(estado.equity * p.risk_per_trade / stop_dist,
                   estado.equity * p.max_position_pct)
    if notional < p.min_notional:
        return Approval(False, "monto menor al mínimo")

    return Approval(True, "ok", round(notional, 2),
                    stop=precio * (1 - stop_dist),
                    take_profit=precio * (1 + p.tp_atr_mult * atr_pct))


def salida_forzada(stop, take_profit, low, high):
    """Revisa stop/TP contra una vela. Si ambos se tocan en la misma vela, asume el stop (caso pesimista)."""
    if low <= stop:
        return "stop_loss", stop
    if high >= take_profit:
        return "take_profit", take_profit
    return None