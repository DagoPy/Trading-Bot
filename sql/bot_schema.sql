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