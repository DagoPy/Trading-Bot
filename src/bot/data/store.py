import sqlite3
import pandas as pd
from bot.config import DB_PATH, SQL_DIR

UPSERT = """
INSERT INTO ohlcv (symbol,timeframe,ts,open,high,low,close,volume)
VALUES (?,?,?,?,?,?,?,?)
ON CONFLICT(symbol,timeframe,ts) DO UPDATE SET
  open=excluded.open, high=excluded.high, low=excluded.low,
  close=excluded.close, volume=excluded.volume
"""


def connect(path=DB_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript((SQL_DIR / "bot_schema.sql").read_text(encoding="utf-8"))
    return con


def save_ohlcv(con, symbol, timeframe, df):
    rows = [(symbol, timeframe, int(r.Index.timestamp() * 1000),
             r.open, r.high, r.low, r.close, r.volume) for r in df.itertuples()]
    with con:
        con.executemany(UPSERT, rows)


def load_ohlcv(con, symbol, timeframe):
    df = pd.read_sql_query(
        "SELECT ts,open,high,low,close,volume FROM ohlcv "
        "WHERE symbol=? AND timeframe=? ORDER BY ts",
        con, params=(symbol, timeframe))
    df.index = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
    return df

def save_decision(con, symbol, timeframe, ts_vela, model, decision, meta):
    with con:
        con.execute(
            "INSERT INTO llm_decisions (ts_vela,symbol,timeframe,model,action,confidence,"
            "reason,latency_s,error,input_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (ts_vela, symbol, timeframe, model, decision.action, decision.confidence,
             decision.reason, meta["latency_s"], meta["error"], meta["input_json"]))


def get_control(con):
    rows = {r[0]: r[1] for r in con.execute("SELECT key, value FROM control").fetchall()}
    return {"paused": rows.get("paused") == "1", "cerrar_todo": rows.get("cerrar_todo") == "1"}


def set_control(con, key, value):
    with con:
        con.execute("INSERT INTO control (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, "1" if value else "0"))