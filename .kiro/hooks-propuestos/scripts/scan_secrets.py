"""Busca credenciales en archivos del repositorio. Nunca imprime valores: solo archivo y tipo de coincidencia.

Uso (desde la raíz del proyecto):
  python .kiro/hooks-propuestos/scripts/scan_secrets.py --staged    # archivos preparados para commit
  python .kiro/hooks-propuestos/scripts/scan_secrets.py --changed   # modificados y nuevos sin confirmar
  python .kiro/hooks-propuestos/scripts/scan_secrets.py RUTA...     # archivos concretos

Comprueba dos cosas:
  1. Patrones de credenciales conocidos (claves de Google, claves privadas, URL de MongoDB con contraseña...).
  2. Que el archivo no contenga el valor de una variable sensible de backend/.env o frontend/.env. Los .env se leen
     solo en memoria para comparar; sus valores no se muestran, no se guardan y no salen del proceso.

Salida: 0 si no hay coincidencias, 1 si las hay, 3 si no se pudo ejecutar. Solo lectura: no modifica ningún archivo.
Solo usa la biblioteca estándar de Python.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENV_FILES = [ROOT / "backend" / ".env", ROOT / "frontend" / ".env"]
# MONGO_URL no se compara por valor (en local es localhost, igual que en .env.example); una URL con contraseña la
# detecta el patrón de MongoDB.
SENSITIVE = ("KEY", "SECRET", "PASSWORD", "TOKEN", "EMAIL", "APP_ID", "SENDER_ID", "MEASUREMENT_ID")
PATTERNS = {
    "clave de API de Google": re.compile(rb"AIza[0-9A-Za-z_\-]{35}"),
    "clave privada": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "URL de MongoDB con usuario y contraseña": re.compile(rb"mongodb(\+srv)?://[^/\s:@\"']+:[^@\s\"']+@"),
    "asignación de secreto": re.compile(rb"(?i)\b(jwt_secret|secret_key|api_key|password)\b\s*[:=]\s*[\"'][^\"'\s]{12,}[\"']"),
}
SKIP_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2", ".ttf", ".pdf", ".zip"}


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [l for l in r.stdout.splitlines() if l.strip()]


def env_values():
    vals = {}
    for p in ENV_FILES:
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if any(h in k.upper() for h in SENSITIVE) and len(v) >= 8 and v.lower() not in ("true", "false"):
                    vals[k] = v.encode("utf-8")
    return vals


def scan(paths):
    vals = env_values()
    found = []
    for rel in paths:
        p = (ROOT / rel).resolve()
        name = p.name
        if p in ENV_FILES or (name.startswith(".env") and not name.endswith(".example")):
            found.append((rel, "archivo .env (nunca debe confirmarse)"))
            continue
        if not p.is_file() or p.suffix.lower() in SKIP_EXT:
            continue
        data = p.read_bytes()
        for label, rx in PATTERNS.items():
            if rx.search(data):
                found.append((rel, label))
        for k, v in vals.items():
            if v in data:
                found.append((rel, f"valor de la variable {k}"))
    return found


def main(argv):
    if "--staged" in argv:
        paths = git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    elif "--changed" in argv:
        paths = git("diff", "--name-only", "--diff-filter=ACMR") + git("ls-files", "--others", "--exclude-standard")
    else:
        paths = [a for a in argv if not a.startswith("--")]
    found = scan(paths)
    print(f"Archivos revisados: {len(paths)}")
    for rel, label in found:
        print(f"  POSIBLE CREDENCIAL: {rel} -> {label}")
    print("Sin coincidencias." if not found else f"{len(found)} coincidencia(s). No se muestran valores.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo ejecutar la revisión: {type(e).__name__}")
        sys.exit(3)
