"""Ejecuta las pruebas unitarias del frontend (node --test sobre src/**/*.test.mjs).

No modifica código ni instala nada: solo necesita Node en el PATH. Las pruebas usan funciones puras de src/lib.
Resultado completo en <temp>/modelcut-hooks/frontend-tests.log; resumen por la salida estándar.
Referencia (2026-11-19): 97/97.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / "frontend"
OUT = Path(tempfile.gettempdir()) / "modelcut-hooks"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tests = sorted(str(p) for p in (FRONTEND / "src").rglob("*.test.mjs") if "node_modules" not in p.parts)
    if not tests:
        print("No hay pruebas *.test.mjs.")
        return 0
    try:
        r = subprocess.run(["node", "--test", "--test-reporter=tap", *tests], cwd=FRONTEND, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    except FileNotFoundError:
        print("Node no está en el PATH: no se ejecutan las pruebas.")
        return 3
    (OUT / "frontend-tests.log").write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
    keep = [l for l in r.stdout.splitlines() if l.startswith(("# tests", "# pass", "# fail"))]
    print(f"Pruebas del frontend: {' · '.join(keep) or 'sin resumen'} (rc={r.returncode})")
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
