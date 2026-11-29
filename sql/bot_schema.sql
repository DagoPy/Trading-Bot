CREATE TABLE IF NOT EXISTS ohlcv (
    symbol    TEXT    NOT NULL,
    timeframe TEXT    NOT NULL,
    ts        INTEGER NOT NULL,  -- ms UTC, inicio de la vela
    open      REAL    NOT NULL,
    high      REAL    NOT NULL,
    low       REAL    NOT NULL,
    close     REAL    NOT NULL,
    volume    REAL    NOT NULL,
    PRIMARY KEY (symbol, timeframe, ts)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS llm_decisions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_vela     INTEGER NOT NULL,   -- vela (ms UTC) sobre la que se decidió
    symbol      TEXT    NOT NULL,
    timeframe   TEXT    NOT NULL,
    model       TEXT    NOT NULL,
    action      TEXT    NOT NULL,
    confidence  REAL,
    reason      TEXT,
    latency_s   REAL,
    error       TEXT,
    input_json  TEXT    NOT NULL,
    created_at  TEXT    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS paper_state (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    state_json TEXT NOT NULL            -- efectivo y posiciones abiertas
);

CREATE TABLE IF NOT EXISTS paper_trades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol      TEXT    NOT NULL,
    ts_entrada  INTEGER NOT NULL,
    ts_salida   INTEGER NOT NULL,
    qty         REAL    NOT NULL,
    entry_price REAL    NOT NULL,
    exit_price  REAL    NOT NULL,
    pnl         REAL    NOT NULL,       -- USDT, ya descontadas comisiones
    pnl_pct     REAL    NOT NULL,
    fees        REAL    NOT NULL,
    reason      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS procesadas (
    symbol    TEXT    NOT NULL,
    timeframe TEXT    NOT NULL,
    ts_vela   INTEGER NOT NULL,
    PRIMARY KEY (symbol, timeframe, ts_vela)
);

CREATE TABLE IF NOT EXISTS backtest_cache (
    key        TEXT PRIMARY KEY,
    action     TEXT NOT NULL,
    confidence REAL NOT NULL,
    reason     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS control (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);