import json
import time
from typing import Literal

import ollama
from pydantic import BaseModel, Field

from bot.config import OLLAMA_MODEL


class Decision(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(max_length=300)


SYSTEM_PROMPT = """Eres un analista de trading conservador para operaciones spot (solo largos, sin apalancamiento).
Recibes: la posición actual, indicadores numéricos de la última vela CERRADA, una 'lectura' con la interpretación YA CALCULADA de cada indicador, y unas pocas velas como contexto.
Decide UNA acción:
- BUY: abrir una posición larga. Solo si NO hay posición abierta.
- SELL: cerrar la posición larga. Solo si hay posición abierta.
- HOLD: no hacer nada.

Reglas:
- Apóyate en 'lectura'. NO reinterpretes los números: si lectura.rsi14 dice 'neutral', el RSI es neutral.
- Solo uses las palabras 'sobreventa' o 'sobrecompra' si lectura.rsi14 las indica.
- Para BUY exige al menos 3 lecturas favorables (alcista, sobre_ema20, sobreventa, zona_baja, volumen alto) y que la tendencia no sea claramente bajista. Si predomina lo bajista, responde HOLD.
- Para SELL (con posición abierta) busca deterioro: lecturas bajistas, debajo_ema20 o sobrecompra.
- Si las señales se contradicen o hay duda, responde HOLD.
- No inventes datos que no estén en la entrada.
- 'confidence' va de 0 a 1 y refleja qué tan claras son las señales.
- 'reason': máximo 2 frases, citando las lecturas usadas.
Responde únicamente con el JSON pedido."""

def _hold(reason):
    return Decision(action="HOLD", confidence=0.0, reason=reason)


def normalizar(d, posicion):
    """Acciones incoherentes con la posición se convierten en HOLD."""
    abierta = bool(posicion.get("abierta"))
    if d.action == "BUY" and abierta:
        return _hold("BUY ignorado: ya hay posición abierta")
    if d.action == "SELL" and not abierta:
        return _hold("SELL ignorado: no hay posición abierta")
    return d

def validar_razon(d, snapshot):
    """Si la razón contradice el RSI real, la acción se descarta (HOLD)."""
    if d.action == "HOLD":
        return d
    rsi = (snapshot.get("indicadores") or {}).get("rsi14")
    txt = d.reason.lower()
    if rsi is not None:
        if "sobreventa" in txt and not rsi < 30:
            return _hold("Razón incoherente: dice sobreventa con RSI no menor a 30")
        if "sobrecompra" in txt and not rsi >= 70:
            return _hold("Razón incoherente: dice sobrecompra con RSI menor a 70")
    return d

def decidir(snapshot, posicion, client=None, model=None):
    """Devuelve (Decision, meta). Nunca lanza excepciones: ante cualquier fallo, HOLD."""
    model = model or OLLAMA_MODEL
    input_json = json.dumps({"posicion": posicion, "mercado": snapshot},
                            ensure_ascii=False, separators=(",", ":"))
    t0 = time.time()
    error = None
    try:
        r = (client or ollama).chat(
            model=model,
            messages=[{"role": "system", "content": SYSTEM_PROMPT},
                      {"role": "user", "content": input_json}],
            format=Decision.model_json_schema(),
            options={"temperature": 0, "seed": 42},
        )
        d = validar_razon(normalizar(Decision.model_validate_json(r.message.content), posicion), snapshot)
    except Exception as e:
        d = _hold("fallback por error")
        error = f"{type(e).__name__}: {e}"[:300]
    meta = {"latency_s": round(time.time() - t0, 2), "error": error, "input_json": input_json}
    return d, meta