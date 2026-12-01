# Trading Bot (Alpaca paper + Ollama)

<p align="center">

![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white) ![Node.js](https://img.shields.io/badge/Node.js-22.20.0-339933?style=flat-square&logo=nodedotjs&logoColor=white) ![Vue](https://img.shields.io/badge/Vue-3.5.46-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white) ![Vite](https://img.shields.io/badge/Vite-8.4.0-646CFF?style=flat-square&logo=vite&logoColor=white) ![TypeScript](https://img.shields.io/badge/TypeScript-6.0.3-3178C6?style=flat-square&logo=typescript&logoColor=white)

![FastAPI](https://img.shields.io/badge/FastAPI-0.163.2-009688?style=flat-square&logo=fastapi&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-3.50.4-003B57?style=flat-square&logo=sqlite&logoColor=white) ![alpaca-py](https://img.shields.io/badge/alpaca--py-0.45.0-F5C400?style=flat-square) ![Ollama](https://img.shields.io/badge/Ollama-0.40.17-000000?style=flat-square&logo=ollama&logoColor=white) ![Modelo](https://img.shields.io/badge/Modelo-gemma3:4b-5B2A86?style=flat-square) ![pytest](https://img.shields.io/badge/pytest-9.2.0-0A9EDC?style=flat-square&logo=pytest&logoColor=white)

![Modo](https://img.shields.io/badge/Modo-paper_trading-1F6FEB?style=flat-square) ![Dinero real](https://img.shields.io/badge/Dinero_real-no-2EA043?style=flat-square) ![Tests](https://img.shields.io/badge/Tests-76_pasando-2EA043?style=flat-square)

</p>

Bot de trading automático para **cripto spot, solo largos y sin apalancamiento**, que opera
únicamente en **paper trading** (dinero virtual). Un modelo local de **Ollama** (`gemma3:4b`)
decide a partir de indicadores técnicos, y una capa de reglas en código (Risk Manager) tiene la
última palabra. Incluye una API (FastAPI) y una interfaz web (Vue + Vite + TypeScript).

> **Proyecto académico. No es una recomendación de inversión.** Nunca opera con dinero real:
> el cliente de Alpaca está fijado a paper y rechaza cualquier endpoint que no lo sea.

![Dashboard](docs/img/dashboard.png)

## Cómo funciona

```
Velas (Alpaca) -> indicadores -> snapshot con lectura calculada por código
      -> Ollama decide (JSON validado; ante cualquier fallo, HOLD)
      -> Risk Manager (tamaño por riesgo, stop/TP por ATR, límites diarios)
      -> ejecutor: Alpaca paper (o simulador local)
      -> SQLite  <-  API FastAPI  <-  interfaz Vue
```

- Una decisión por **vela cerrada de 1h** (BTC/USD y ETH/USD).
- Los indicadores se interpretan **en código** (por ejemplo, RSI < 30 = sobreventa) y el modelo
  decide sobre esas lecturas. Un modelo de 4B no aplicaba bien los umbrales numéricos por sí solo.
- El Risk Manager arriesga un 1 % del capital por operación, con stop a 2 ATR, take profit a 3 ATR,
  tope del 25 % del capital por posición, límite de pérdida diaria y máximo de operaciones diarias.
- Las salidas (venta, stop, take profit) nunca se bloquean; los límites solo frenan entradas.
- El bot maneja un capital virtual de 1,000 USD, independiente del saldo de la cuenta de paper.

## Requisitos

- Python 3.10 o superior
- Node.js 20.19+ o 22+ (para la interfaz)
- [Ollama](https://ollama.com) con un modelo descargado (probado con `gemma3:4b`, ~3 GB en memoria)
- Cuenta de **paper trading** gratuita en [Alpaca](https://alpaca.markets) y sus API keys

## Instalación

```bash
git clone <URL-DE-TU-REPO>
cd <carpeta>
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
cd web && npm install && cd ..
ollama pull gemma3:4b
```

Copia `.env.example` a `.env` y completa:

```env
MODE=paper
BROKER=alpaca
OLLAMA_MODEL=gemma3:4b
APCA_API_KEY_ID=<key de paper>
APCA_API_SECRET_KEY=<secret de paper>
CONTROL_TOKEN=<token aleatorio>
```

Genera el token con `python -c "import secrets; print(secrets.token_urlsafe(24))"`.
**`.env` no se sube a git. Nunca compartas tus llaves.**

## Uso

1. Descarga el histórico (una vez): `python scripts/download_data.py`
2. Comprueba la conexión: `python scripts/alpaca_check.py`
3. Lanza cada proceso en su propia terminal (con el venv activo):

```bash
python scripts/run_bot.py --ejecutor alpaca      # el bot
uvicorn bot.api.app:app --host 127.0.0.1 --port 8000   # la API
cd web && npm run dev                            # la interfaz -> http://localhost:5173
```

Ollama debe estar abierto. Si detienes el bot, al volver a lanzarlo recupera su estado, reconcilia
las posiciones con Alpaca y no reprocesa velas ya vistas. Usa siempre el mismo ejecutor para una
misma base de datos (`--ejecutor local` es el simulador propio, sin Alpaca).

La interfaz muestra estado, equity, aciertos, posiciones, operaciones, decisiones del modelo, gráfico
de velas con operaciones, curva de equity y los controles **Pausar**, **Reanudar** y
**Cerrar todo y pausar** (vende todo a mercado y pausa el bot).

## Scripts útiles

| Comando | Para qué sirve |
|---|---|
| `pytest -q` | Corre los tests (76) |
| `python scripts/reporte.py` | Reporte de las operaciones reales del paper (aciertos, PnL, profit factor) |
| `python scripts/backtest.py` | Backtest de 14 días: regla simple, Gemma y comprar-y-mantener |
| `python scripts/validar.py` | Validación en varias ventanas (tarda unas 2 horas con Ollama) |
| `python scripts/alpaca_diag.py BTC/USD 10` | Mide el costo real de una compra y venta en paper |

## Resultados

Backtest con el flujo completo, comisión de 0.25 % por lado (la de Alpaca para cripto, nivel 1) y
slippage supuesto de 0.03 %, en **12 ventanas de 14 días** (BTC y ETH, un periodo bajista):

| Estrategia | Aciertos | PnL neto (8 ventanas de validación) | Profit factor |
|---|---|---|---|
| Regla simple (sin LLM) | 24/82 = 29.3 % | -121.96 USD | 0.34 |
| Gemma | 28/66 = 42.4 % (IC95 % 31.2–54.4 %) | -80.43 USD | 0.50 |

- El criterio del 20 % de aciertos se cumple en el backtest, pero **el bot no es rentable**: la
  relación entre ganancia y pérdida promedio (~0.7) y el costo de ~0.6 % por operación completa
  superan la ventaja.
- La mejora de Gemma frente a la regla simple **no es concluyente** con estas muestras.
- Resultados del paper trading en vivo: ver [`docs/RESULTADOS.md`](docs/RESULTADOS.md).

![Velas](docs/img/velas.png)

## Limitaciones

- Los backtests cubren un único periodo bajista; parte del buen resultado frente a comprar y
  mantener se explica por estar fuera del mercado.
- Stop y take profit se revisan una vez por vela (1h): la salida real puede ser peor que la simulada.
- El slippage del backtest es un supuesto. En paper, una orden por monto (`notional`) invierte
  ~98 % de lo pedido y la comisión se descuenta del activo recibido.
- La curva de equity de la interfaz solo refleja operaciones cerradas.
- El modelo es pequeño (4B) y puede equivocarse; por eso toda orden pasa por el Risk Manager.
- Todo corre en un equipo local: si se apaga o se suspende, el bot deja de operar.

## Seguridad

- Solo paper: `PAPER = True` fijo en `src/bot/alpaca_client.py`, con rechazo de endpoints que no sean
  de paper.
- Las llaves viven solo en `.env` (ignorado por git). Si alguna se filtra, revócala y genera otra.
- La API escucha solo en `127.0.0.1`; las acciones de control exigen un token (`X-Control-Token`) que
  el proxy de Vite agrega del lado del servidor.

## Estructura

```
src/bot/        config, datos (Alpaca/MEXC), indicadores, decisión con Ollama, risk, ejecutores,
                runner, backtest, API
scripts/        descarga, bot, backtest, validación, reporte, diagnóstico
sql/            esquema de SQLite
tests/          pruebas unitarias (pytest)
web/            interfaz Vue + Vite + TypeScript
docs/           contexto del proyecto, resultados y capturas
```