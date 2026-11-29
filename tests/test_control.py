from bot.data.store import connect, get_control, set_control
from bot.execution.paper import PaperExecutor
from bot.runner import atender_cierre


def _con(tmp_path):
    con = connect(tmp_path / "t.db")
    with con:
        con.execute("INSERT INTO ohlcv VALUES (?,?,?,?,?,?,?,?)",
                    ("BTC/USD", "1h", 1000, 100, 100, 100, 100.0, 1))
    return con


def test_control_por_defecto(tmp_path):
    con = connect(tmp_path / "t.db")
    assert get_control(con) == {"paused": False, "cerrar_todo": False}


def test_set_y_get(tmp_path):
    con = connect(tmp_path / "t.db")
    set_control(con, "paused", True)
    assert get_control(con)["paused"] is True
    set_control(con, "paused", False)
    assert get_control(con)["paused"] is False


def test_sin_orden_pendiente_no_hace_nada(tmp_path):
    con = _con(tmp_path)
    ex = PaperExecutor(1000.0, con=con)
    ex.abrir("BTC/USD", 100.0, 200.0, 98.0, 103.0, ts=1)
    assert atender_cierre(con, ex, ["BTC/USD"], "1h") == []
    assert "BTC/USD" in ex.positions


def test_cerrar_todo_cierra_y_pausa(tmp_path):
    con = _con(tmp_path)
    ex = PaperExecutor(1000.0, con=con)
    ex.abrir("BTC/USD", 100.0, 200.0, 98.0, 103.0, ts=1)
    set_control(con, "cerrar_todo", True)
    ev = atender_cierre(con, ex, ["BTC/USD"], "1h")
    assert ev[0]["evento"] == "cierre_manual"
    assert not ex.positions
    ctl = get_control(con)
    assert ctl["paused"] is True and ctl["cerrar_todo"] is False
    assert ex.trades[0]["reason"] == "kill_switch"


def test_cierre_fallido_conserva_la_orden(tmp_path):
    class Falla(PaperExecutor):
        def cerrar(self, *a, **k):
            return None

    con = _con(tmp_path)
    ex = Falla(1000.0, con=con)
    ex.abrir("BTC/USD", 100.0, 200.0, 98.0, 103.0, ts=1)
    set_control(con, "cerrar_todo", True)
    ev = atender_cierre(con, ex, ["BTC/USD"], "1h")
    assert ev[-1]["evento"] == "cierre_incompleto"
    ctl = get_control(con)
    assert ctl["cerrar_todo"] is True and ctl["paused"] is True
    assert "BTC/USD" in ex.positions