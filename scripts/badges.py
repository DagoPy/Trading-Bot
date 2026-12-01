import json
import re
import sqlite3
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ESTILO = "flat-square"  # prueba también: "for-the-badge", "flat", "plastic"
WEB = Path(__file__).resolve().parents[1] / "web" / "node_modules"


def cmd(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def py_pkg(nombre):
    try:
        return version(nombre)
    except PackageNotFoundError:
        return None


def js_pkg(nombre):
    p = WEB / nombre / "package.json"
    return json.loads(p.read_text(encoding="utf-8"))["version"] if p.exists() else None


def esc(s):  # shields.io: guion = "--", guion bajo = "__", espacio = "_"
    return str(s).replace("-", "--").replace("_", "__").replace(" ", "_")


def badge(label, valor, color, logo=None):
    if not valor:
        return None
    url = f"https://img.shields.io/badge/{esc(label)}-{esc(valor)}-{color}?style={ESTILO}"
    if logo:
        url += f"&logo={logo}&logoColor=white"
    return f"![{label}]({url})"


ollama = re.search(r"(\d+\.\d+\.\d+)", cmd(["ollama", "--version"]))
node = cmd(["node", "-v"]).lstrip("v")
tests = sys.argv[1] if len(sys.argv) > 1 else None

lineas = [
    [badge("Python", f"{sys.version_info.major}.{sys.version_info.minor}", "3776AB", "python"),
     badge("Node.js", node, "339933", "nodedotjs"),
     badge("Vue", js_pkg("vue"), "4FC08D", "vuedotjs"),
     badge("Vite", js_pkg("vite"), "646CFF", "vite"),
     badge("TypeScript", js_pkg("typescript"), "3178C6", "typescript")],
    [badge("FastAPI", py_pkg("fastapi"), "009688", "fastapi"),
     badge("SQLite", sqlite3.sqlite_version, "003B57", "sqlite"),
     badge("alpaca-py", py_pkg("alpaca-py"), "F5C400"),
     badge("Ollama", ollama.group(1) if ollama else None, "000000", "ollama"),
     badge("Modelo", "gemma3:4b", "5B2A86"),
     badge("pytest", py_pkg("pytest"), "0A9EDC", "pytest")],
    [badge("Modo", "paper trading", "1F6FEB"),
     badge("Dinero real", "no", "2EA043"),
     badge("Tests", f"{tests} pasando" if tests else None, "2EA043")],
]

for fila in lineas:
    print(" ".join(b for b in fila if b))
    print()