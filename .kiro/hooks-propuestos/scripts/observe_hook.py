"""Hook observador TEMPORAL (PreToolUse). Nunca bloquea: siempre sale con código 0.

Registra SOLO estructura, para saber qué recibe un hook de Kiro antes de diseñar la guardia:
  - evento y nombre de la herramienta;
  - nombres de los campos de primer nivel y de tool_input, con el TIPO de cada uno (str, dict, list...);
  - si la entrada llegó vacía, si es JSON y si el directorio de trabajo es la raíz del proyecto (sí/no).
NUNCA registra valores, rutas, comandos, argumentos, prompts, session_id ni cwd. Los nombres que no parecen un
identificador simple se registran como "<otro>" (evita que un valor se cuele como nombre de campo).
Registro: %TEMP%\\modelcut-hooks\\observer.log (fuera del proyecto). Solo la biblioteca estándar.
"""
import json
import os
import re
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = Path(tempfile.gettempdir()) / "modelcut-hooks" / "observer.log"
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,40}$")


def safe(name):
    return name if isinstance(name, str) and IDENT.match(name) else "<otro>"


def shape(obj):
    """Nombres de campo y tipo, sin valores. Un solo nivel."""
    if not isinstance(obj, dict):
        return type(obj).__name__
    return {safe(k): type(v).__name__ for k, v in obj.items()}


def read_stdin(timeout=5.0):
    box = {"data": None}

    def run():
        try:
            box["data"] = sys.stdin.read()
        except Exception:  # noqa: BLE001
            box["data"] = None

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout)
    return box["data"], t.is_alive()


def main():
    raw, timed_out = read_stdin()
    rec = {"t": datetime.now().isoformat(timespec="seconds"), "stdin_vacio": not raw, "stdin_sin_cerrar": timed_out}
    try:
        rec["cwd_es_proyecto"] = Path(os.getcwd()).resolve() == ROOT
    except OSError:
        rec["cwd_es_proyecto"] = None
    if raw:
        try:
            data = json.loads(raw)
            rec["json"] = True
            if isinstance(data, dict):
                rec["evento"] = safe(data.get("hook_event_name") or data.get("hookEventName"))
                rec["herramienta"] = safe(data.get("tool_name") or data.get("toolName"))
                rec["campos"] = shape(data)
                for key in ("tool_input", "toolInput", "toolArgs"):
                    if key in data:
                        rec["campos_tool_input"] = shape(data[key])
        except (json.JSONDecodeError, ValueError):
            rec["json"] = False
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - el observador nunca debe afectar a la herramienta
        pass
    sys.exit(0)
