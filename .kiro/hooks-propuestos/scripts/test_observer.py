"""Prueba del observador con entradas FICTICIAS. No usa credenciales ni archivos reales.

Envía al observador cargas con la forma documentada de Kiro IDE 1.x (snake_case) y la antigua (camelCase), con
valores marcados como FICTICIO_*. Comprueba que siempre sale con 0 y que el registro no contiene ningún valor.
El registro se escribe en una carpeta temporal propia (no en el registro real del observador).
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

OBS = Path(__file__).resolve().with_name("observe_hook.py")
M = "FICTICIO"
CASES = [
    ("execute_pwsh", {"command": f"type {M}_ruta\\.env", "cwd": f"C:\\{M}_dir", "run_in_background": False, "timeout": 60000}),
    ("grep_search", {"query": f"{M}_CLAVE", "includePattern": f"**/{M}/*.env", "excludePattern": None}),
    ("read_file", {"path": f"C:\\{M}\\.env", "offset": 0, "limit": 10}),
    ("file_search", {"query": f".env{M}", "explanation": f"{M} explicación"}),
    ("invoke_sub_agent", {"name": "context-gatherer", "prompt": f"lee {M}.env", "explanation": f"{M}"}),
    ("fs_write", {"path": f"{M}.txt", "text": f"{M}_contenido"}),
]


def run(payload, logdir):
    env = {**os.environ, "TEMP": logdir, "TMP": logdir}
    return subprocess.run([sys.executable, str(OBS)], input=payload, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=20)


def main():
    fails = 0
    with tempfile.TemporaryDirectory() as d:
        payloads = []
        for tool, ti in CASES:
            payloads.append(json.dumps({"session_id": f"sess_{M}", "hook_event_name": "PreToolUse", "cwd": f"C:\\{M}",
                                        "tool_name": tool, "tool_input": ti}))
        payloads.append(json.dumps({"toolName": "execute_pwsh", "toolArgs": {"command": f"{M}"}}))  # formato antiguo
        payloads.append(json.dumps({"tool_name": "x", "tool_input": {f"{M} con espacios": 1}}))  # nombre de campo raro
        payloads += ["", "no es json", "[1,2]"]
        for p in payloads:
            r = run(p, d)
            ok = r.returncode == 0 and not r.stdout and not r.stderr
            fails += not ok
            print(f"{'PASS' if ok else 'FAIL'}  sale con 0 y sin salida  ({p[:30] and 'carga' or 'vacía'})")
        log = Path(d) / "modelcut-hooks" / "observer.log"
        text = log.read_text(encoding="utf-8") if log.exists() else ""
        lines = [json.loads(l) for l in text.splitlines() if l.strip()]
        checks = [
            (len(lines) == len(payloads), f"una línea por llamada ({len(lines)}/{len(payloads)})"),
            (M not in text, "ningún valor ficticio en el registro"),
            (".env" not in text and "C:\\" not in text and "sess_" not in text, "ni rutas, ni .env, ni session_id"),
            (lines and lines[1].get("campos_tool_input") == {"query": "str", "includePattern": "str", "excludePattern": "NoneType"},
             "grep_search: solo nombres y tipos de campos"),
            (lines and lines[0].get("herramienta") == "execute_pwsh", "nombre de la herramienta registrado"),
            (lines and lines[7].get("campos_tool_input") == {"<otro>": "int"}, "nombre de campo no estándar -> <otro>"),
        ]
        for ok, label in checks:
            fails += not ok
            print(f"{'PASS' if ok else 'FAIL'}  {label}")
        print("\nEjemplo de línea registrada:", json.dumps(lines[1], ensure_ascii=False) if lines else "(ninguna)")
    print(f"\n{'TODO CORRECTO' if not fails else f'{fails} FALLO(S)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
