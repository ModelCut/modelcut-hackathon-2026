"""Genera backend/tests/fixtures/golden_engine.json con los resultados ACTUALES del motor (paso 1.0).

Uso (desde backend/):  .venv\\Scripts\\python.exe tests/generate_golden.py [--overwrite]

Solo debe regenerarse cuando un cambio del motor esté autorizado y sus diferencias se hayan revisado una por una.
Sin --overwrite se niega a sustituir una foto existente. Usa solo datos ficticios.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, build_all  # noqa: E402

if __name__ == "__main__":
    if GOLDEN_FILE.exists() and "--overwrite" not in sys.argv:
        sys.exit(f"Ya existe {GOLDEN_FILE.name}. Usa --overwrite solo con un cambio del motor autorizado y revisado.")
    data = build_all()
    again = build_all()
    if data != again:
        sys.exit("El motor no es determinista con estas entradas: no se escribe la foto.")
    GOLDEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN_FILE.write_text(json.dumps(data, sort_keys=True, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{GOLDEN_FILE.name}: {len(data['modules'])} casos de módulo y {len(data['projects'])} proyectos")
