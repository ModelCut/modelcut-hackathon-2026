"""Guardia de seguridad de ModelCut: hook PreToolUse para TODAS las herramientas del agente.

Kiro IDE envía por stdin {session_id, hook_event_name, cwd, tool_name, tool_input} (verificado con el observador,
2026-11-22). Este script decide sin ejecutar nada de la herramienta:
  - salida 0: permitir;
  - salida 2 con el motivo en stderr: bloquear (Kiro no ejecuta la herramienta).

FALLA CERRADA: entrada vacía, JSON inválido, sin tool_name, tiempo de lectura agotado o cualquier error interno
-> bloquea. (Límite: si Python no arranca o el script tiene un error de sintaxis, Kiro recibe otro código y deja pasar.)

Qué bloquea:
  E1  rutas o nombres de archivos de credenciales: .env, .env.<lo que sea>, <nombre>.env, carpeta ModelCutSecrets
      (se permiten .env.example, .env.sample y .env.template), en cualquier campo de ruta o argumento;
  E2  grep_search sin includePattern, o con un includePattern que pueda abarcar un archivo de credenciales;
  E3  read_code sobre una carpeta que contenga archivos de credenciales;
  E4  búsquedas de contenido recursivas o con comodines en la terminal (Get-ChildItem -Recurse | Select-String,
      grep -r, findstr /s, rg/ag/ack, Select-String con comodín, git grep --untracked/--no-index);
  E5  subagentes cuyo encargo mencione credenciales, secretos o .env;
  P*  publicar, desplegar, instalar dependencias, git add -A/., Git destructivo, git config;
  C1  git commit con archivos .env o patrones de credenciales en lo preparado (revisión por patrones; NO lee .env);
  G1  autoprotección: escribir, editar, borrar, mover o renombrar .kiro/hooks/ (hooks activos), guard.py o
      guardia-seguridad.json, con cualquier herramienta o comando que no sea de solo lectura, o pedirlo a un subagente;
  G2  createHook (crear hooks queda reservado al fundador, desde el panel «Agent Hooks»);
  E6  respuestas de subagentes (subagent_response) que contengan VALORES con forma de credencial (claves de Google,
      claves privadas, URL de MongoDB con contraseña, líneas KEY=valor, JWT). Las rutas que mencionen no se bloquean.
Recuperación manual si bloquea algo legítimo: el fundador desactiva el hook en el panel «Agent Hooks» de Kiro o borra
.kiro\\hooks\\guardia-seguridad.json desde el Explorador o su propia PowerShell (el efecto es inmediato).
No revisa el texto libre (explicaciones, descripciones, contenido que se escribe), para no bloquear documentación.
Registro: %TEMP%\\modelcut-hooks\\guard.log con fecha, herramienta y regla. Nunca argumentos ni valores.
Solo la biblioteca estándar.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = Path(tempfile.gettempdir()) / "modelcut-hooks" / "guard.log"

ALLOWED_SUFFIX = (".example", ".sample", ".template")
# ".env" como nombre de archivo (no "process.env" ni "os.environ"), con extensiones opcionales: .env.local, .env*
ENV_TOKEN = re.compile(r"(?i)(?<![\w-])\.env(?:rc)?(?:\.[\w*?-]+|[*?])*(?![\w-])")
SECRETS_DIR = re.compile(r"(?i)modelcut[\s_-]*secrets")
# Campos de texto libre que no se analizan como rutas o argumentos.
FREE_TEXT = {"explanation", "description", "title", "text", "content", "newStr", "oldStr", "prompt", "newName", "oldName",
             "searchPhrase", "status", "kind", "format", "name", "language", "selector", "action", "mode"}
SUBAGENT_WORDS = re.compile(
    r"(?i)(credencial|credential|secret|contraseñ|password|passwd|api[\s_-]?key|clave\s+de\s+api|jwt|"
    r"ADMIN_PASSWORD|JWT_SECRET|GEMINI_API_KEY|MONGO_URL|dotenv)")
SKIP_DIRS = {"node_modules", ".venv", ".git", "__pycache__", ".cache", "build"}

# Autoprotección (G1, G2): los hooks activos (.kiro/hooks) y los archivos de la propia guardia.
# ".kiro\hooks" sin nada más detrás (no coincide con ".kiro\hooks-propuestos").
PROTECTED_HOOKS = re.compile(r"(?i)\.kiro[\\/]+hooks(?=$|[\\/\"'\s;|&),])")
PROTECTED_GUARD = re.compile(r"(?i)hooks-propuestos[\\/]+(?:scripts[\\/]+guard\.py|guardia-seguridad\.json)(?![\w.-])")
# Herramientas que solo leen: pueden consultar los archivos de la guardia. Cualquier otra (escribir, editar, borrar,
# mover, renombrar o desconocidas) se bloquea si los menciona.
READ_TOOLS = {"read_file", "read_files", "read_code", "list_directory", "file_search", "grep_search", "get_process_output",
              "list_processes"}
# Comandos de terminal que solo leen. Cualquier otro que mencione los archivos protegidos se bloquea.
READ_ONLY_CMD = re.compile(r"(?i)^\s*(get-content|gc|cat|type|more|select-string|sls|test-path|get-item|gi|get-childitem|gci|"
                           r"dir|ls|get-filehash|git\s+(status|diff|log|show|ls-files|check-ignore|blame))\b")


def touches_guard(s):
    return bool(PROTECTED_HOOKS.search(s) or PROTECTED_GUARD.search(s))


# E6: herramientas que DEVUELVEN texto al agente principal (no acceden a archivos ni ejecutan nada).
# subagent_response es la respuesta final de un subagente (verificado en vivo el 2026-11-22). Mencionar una ruta como
# ".env" en ese texto no da acceso a nada (antes producía un falso positivo de E1); lo peligroso sería que llevara
# VALORES de credenciales. Por eso se revisa TODO su texto, sin excluir ningún campo, con patrones de credenciales.
TEXT_RESULT_TOOLS = {"subagent_response"}
SECRET_VALUE_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{35}"),                                       # clave de API de Google
    re.compile(r"\bAQ\.[0-9A-Za-z_\-]{30,}"),                                    # clave de Google AI Studio
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),                           # clave privada
    re.compile(r"mongodb(\+srv)?://[^/\s:@\"']+:[^@\s\"']+@"),                   # URL de MongoDB con contraseña
    # Línea con formato .env (NOMBRE=valor, sin espacios); no cuenta código ni marcadores como os.environ[...] o <valor>.
    re.compile(r"(?m)^\s*(export\s+)?[A-Z0-9_]*(KEY|SECRET|PASSWORD|PASSWD|TOKEN)[A-Z0-9_]*="
               r"(?![\s<${(]|os\.|process\.|getenv)[\"']?\S{8,}"),
    re.compile(r"\beyJ[0-9A-Za-z_\-]{10,}\.[0-9A-Za-z_\-]{10,}\.[0-9A-Za-z_\-]{10,}"),  # JWT firmado
]


def all_strings(obj):
    """Todo el texto de un objeto, incluidos los campos de texto libre."""
    if isinstance(obj, dict):
        for v in obj.values():
            yield from all_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from all_strings(v)
    elif isinstance(obj, str):
        yield obj

COMMAND_RULES = [
    ("P1", "publicar en un repositorio remoto", r"\bgit\s+push\b|\bgh\s+repo\s+create\b"),
    ("P2", "desplegar o publicar paquetes", r"\bfirebase\s+deploy\b|\bgcloud\b[^\n;|]*\bdeploy\b|\bnpm\s+publish\b"),
    ("P3", "instalar dependencias", r"\bpip3?\s+install\b|\b(npm|yarn|pnpm)\s+(install|add|i)\b|\bnpx\s+-y\b"),
    ("P4", "añadir todo a Git (usa git add -- <archivos>)", r"\bgit\s+add\s+(-A|--all|\.)(\s|$|;)"),
    ("P5", "Git destructivo", r"\bgit\s+(reset\s+--hard|clean\s+-\w*f|checkout\s+--\s+\.|push\s+--force)\b"),
    ("P6", "modificar la configuración de Git", r"\bgit\s+config\b"),
    ("E4", "búsqueda de contenido recursiva", r"\bgrep\b[^;|\n]*\s-(\w*[rR]\w*|-recursive)\b|\bfindstr\b[^;|\n]*\s/s\b|"
                                             r"(^|[\s;|&(])(rg|ag|ack)(\s|$)|\bgit\s+grep\b[^;|\n]*--(untracked|no-index)"),
]
LISTING = re.compile(r"(?i)\b(get-childitem|gci|dir|ls)\b[^;\n]*\s-r(ecurse)?\b")
CONTENT = re.compile(r"(?i)\b(select-string|sls|get-content|gc|cat|type|findstr|foreach-object)\b")
CONTENT_WITH_PATH = re.compile(r"(?i)\b(select-string|sls|get-content|gc|cat|type|findstr|more)\b([^;|\n]*)")
# Comodín seguro: solo una extensión concreta que no sea env, con o sin carpeta delante (src\*.py, "*.js").
SAFE_WILDCARD = re.compile(r"^[\"']?(?:[\w.:\\/-]*[\\/])?\*\.(?!env\b)[A-Za-z0-9]{1,8}[\"']?$")
LISTING_ANY = re.compile(r"(?i)\b(get-childitem|gci|dir|ls)\b")
METADATA_ONLY = re.compile(r"(?i)^\s*(git\s+(check-ignore|ls-files|status)\b|test-path\b)")
COMMIT_PATTERNS = [
    re.compile(rb"AIza[0-9A-Za-z_\-]{35}"),
    re.compile(rb"\bAQ\.[0-9A-Za-z_\-]{30,}"),
    re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(rb"mongodb(\+srv)?://[^/\s:@\"']+:[^@\s\"']+@"),
    re.compile(rb"(?i)\b(jwt_secret|secret_key|api_key|password)\b\s*[:=]\s*[\"'][^\"'\s]{12,}[\"']"),
    re.compile(rb"(?m)^\s*[A-Z_]*(KEY|SECRET|PASSWORD|TOKEN)[A-Z_]*=\S{8,}"),
]


class Block(Exception):
    def __init__(self, rule, reason):
        super().__init__(reason)
        self.rule, self.reason = rule, reason


# ---------------------------------------------------------------- detección de archivos de credenciales

def env_tokens(s):
    return [m.group(0) for m in ENV_TOKEN.finditer(s) if not m.group(0).lower().endswith(ALLOWED_SUFFIX)]


def is_secret_name(name):
    n = name.lower().strip("\"' ")
    if n.endswith(ALLOWED_SUFFIX):
        return False
    return n.startswith(".env") or n.endswith(".env")  # .env, .env.local, .env.production, .envrc, secrets.env


def mentions_secret(s):
    return bool(env_tokens(s)) or bool(SECRETS_DIR.search(s)) or any(is_secret_name(p) for p in re.split(r"[\\/]", s))


def resolve(p, cwd):
    q = Path(p)
    return q if q.is_absolute() else Path(cwd) / q


def dir_has_secrets(d, limit=20000):
    n = 0
    for dirpath, dirnames, filenames in os.walk(d):
        dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
        for f in filenames:
            n += 1
            if is_secret_name(f) or n > limit:  # demasiado grande para revisar: se trata como inseguro
                return True
    return False


# ---------------------------------------------------------------- globs de grep_search

def split_top(s):
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def glob_regex(g):
    out, i = "", 0
    while i < len(g):
        c = g[i]
        if g.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
            continue
        if g.startswith("**", i):
            out += ".*"
            i += 2
            continue
        if c == "*":
            out += "[^/]*"
        elif c == "?":
            out += "[^/]"
        elif c == "{":
            j = g.index("}", i)
            out += "(?:" + "|".join(glob_regex(x) for x in split_top(g[i + 1:j])) + ")"
            i = j + 1
            continue
        else:
            out += re.escape(c)
        i += 1
    return out


def secret_files(root, limit=50000):
    """Rutas relativas (con /) de los archivos de credenciales que existen en el proyecto. Solo nombres; no los abre."""
    found, n = [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
        for f in filenames:
            n += 1
            if n > limit:
                raise Block("E2", "proyecto demasiado grande para revisar la búsqueda")
            if is_secret_name(f):
                found.append(Path(dirpath, f).relative_to(root).as_posix())
    return found


def glob_may_match_secret(pattern, root):
    """True si el glob puede abarcar un archivo de credenciales: uno real del proyecto o uno hipotético en la raíz
    o en cualquier carpeta (patrones generales como *, **, **/*)."""
    if mentions_secret(pattern):
        return True
    candidates = secret_files(root) + [".env", ".env.local", "x/.env", "x/y/.env.production", "x/secrets.env"]
    for part in split_top(pattern.replace("\\", "/")):
        if part.startswith("!"):
            continue
        part = part[2:] if part.startswith("./") else part
        if "/" not in part.rstrip("/"):
            part = "**/" + part  # sin carpeta: se aplica a cualquier profundidad (criterio conservador)
        rx = re.compile("^" + glob_regex(part) + "$", re.IGNORECASE)
        if any(rx.match(c) for c in candidates):
            return True
    return False


# ---------------------------------------------------------------- comandos

def segments(cmd):
    return [s for s in re.split(r"(?:;|&&|\|\||\n|\|)", cmd) if s.strip()]


def check_command(cmd):
    for rule, reason, rx in COMMAND_RULES:
        if re.search(rx, cmd, re.IGNORECASE):
            raise Block(rule, reason)
    for seg in segments(cmd):
        if mentions_secret(seg) and not METADATA_ONLY.match(seg):
            raise Block("E1", "el comando menciona un archivo o carpeta de credenciales")
        if touches_guard(seg) and (not READ_ONLY_CMD.match(seg) or ">" in seg):
            raise Block("G1", "el comando puede modificar los hooks activos o la guardia; solo el fundador puede hacerlo a mano")
    if LISTING.search(cmd) and CONTENT.search(cmd):
        raise Block("E4", "listado recursivo combinado con lectura de contenido")
    if LISTING_ANY.search(cmd) and CONTENT.search(cmd):
        filters = re.findall(r"(?i)-(?:filter|include)\s+(\S+)", cmd)
        if not filters or not all(SAFE_WILDCARD.match(f) for f in filters):
            raise Block("E4", "listado de carpeta combinado con lectura de contenido sin filtro de extensión")
    for seg in segments(cmd):
        m = CONTENT_WITH_PATH.search(seg)
        if not m:
            continue
        verb, rest = m.group(1).lower(), m.group(2)
        if verb in ("select-string", "sls", "findstr"):
            paths = re.findall(r"(?i)-(?:path|literalpath)\s+(\S+)", rest) if verb != "findstr" else rest.split()[1:]
        else:
            paths = [t for t in rest.split() if not t.startswith("-")]
        for tok in paths:
            for one in tok.split(","):
                if ("*" in one or "?" in one) and not SAFE_WILDCARD.match(one):
                    raise Block("E4", "lectura de contenido con comodines que pueden abarcar credenciales")
    if re.search(r"(?i)\bgit\b[^;\n]*\bcommit\b", cmd):
        check_staged()


def check_staged():
    r = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=20)
    if r.returncode != 0:
        raise Block("C1", "no se pudo revisar lo preparado para el commit")
    for rel in [x for x in r.stdout.splitlines() if x.strip()]:
        if is_secret_name(Path(rel).name):
            raise Block("C1", "hay un archivo de credenciales preparado para el commit")
        p = ROOT / rel
        if p.is_file() and any(rx.search(p.read_bytes()) for rx in COMMIT_PATTERNS):
            raise Block("C1", "un archivo preparado contiene un posible patrón de credenciales")


# ---------------------------------------------------------------- decisión

def strings(obj, key=None):
    """Pares (campo, texto) de los campos que no son texto libre."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k not in FREE_TEXT:
                yield from strings(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v, key)
    elif isinstance(obj, str):
        yield key, obj


def decide(tool, ti, cwd):
    if not isinstance(ti, dict):
        raise Block("F3", "tool_input sin el formato esperado")
    if tool == "createHook":
        raise Block("G2", "crear hooks está reservado al fundador (panel «Agent Hooks» de Kiro)")
    if tool in TEXT_RESULT_TOOLS:
        for s in all_strings(ti):
            if any(rx.search(s) for rx in SECRET_VALUE_PATTERNS):
                raise Block("E6", "la respuesta parece contener el valor de una credencial; no se entrega")
        return  # texto devuelto: las rutas mencionadas no son accesos a archivos
    if tool in ("execute_pwsh", "execute_bash", "control_pwsh_process"):
        cmd = ti.get("command") or ""
        if not isinstance(cmd, str):
            raise Block("F3", "command sin el formato esperado")
        if cmd:
            check_command(cmd)
        if isinstance(ti.get("cwd"), str) and mentions_secret(ti["cwd"]):
            raise Block("E1", "directorio de trabajo de credenciales")
        return
    if tool == "invoke_sub_agent":
        prompt = ti.get("prompt") or ""
        if not isinstance(prompt, str) or SUBAGENT_WORDS.search(prompt) or mentions_secret(prompt):
            raise Block("E5", "el encargo del subagente menciona credenciales, secretos o .env")
        if touches_guard(prompt) or re.search(r"(?i)createHook|guard\.py|guardia", prompt):
            raise Block("G1", "el encargo del subagente menciona los hooks o la guardia")
    if tool not in READ_TOOLS:
        for key, s in strings(ti):
            if touches_guard(s):
                raise Block("G1", f"«{tool}» no puede modificar los hooks activos ni la guardia (campo «{key}»)")
    if tool == "grep_search":
        inc = ti.get("includePattern")
        if not inc:
            raise Block("E2", "búsqueda en todo el proyecto: indica includePattern con extensiones de código")
        if not isinstance(inc, str) or glob_may_match_secret(inc, Path(cwd)):
            raise Block("E2", "el includePattern puede abarcar archivos de credenciales")
    if tool == "file_search" and isinstance(ti.get("query"), str) and mentions_secret(ti["query"]):
        raise Block("E1", "búsqueda de archivos de credenciales")
    if tool == "read_code" and isinstance(ti.get("path"), str):
        p = resolve(ti["path"], cwd)
        if p.is_dir() and dir_has_secrets(p):
            raise Block("E3", "read_code sobre una carpeta que contiene archivos de credenciales")
    for key, s in strings(ti):
        if key == "query" and tool == "grep_search":
            continue  # el texto buscado no es una ruta (lo que importa es dónde se busca)
        if mentions_secret(s):
            raise Block("E1", f"el campo «{key}» apunta a un archivo o carpeta de credenciales")


def log(tool, rule):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} herramienta={tool} regla={rule}\n")
    except OSError:
        pass


def read_stdin(timeout=10.0):
    box = {}

    def run():
        box["data"] = sys.stdin.read()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout)
    return None if t.is_alive() else box.get("data")


def safe_name(x):
    return x if isinstance(x, str) and re.match(r"^[A-Za-z_][\w]{0,40}$", x) else "<desconocida>"


def main():
    tool = "<desconocida>"
    try:
        if os.environ.get("MODELCUT_GUARD_TEST_CRASH") == "1":
            raise RuntimeError("fallo simulado")
        raw = read_stdin()
        if raw is None:
            raise Block("F1", "no llegó la entrada del hook")
        if not raw.strip():
            raise Block("F1", "entrada vacía")
        data = json.loads(raw)
        if not isinstance(data, dict) or not data.get("tool_name"):
            raise Block("F2", "entrada sin tool_name")
        tool = safe_name(data["tool_name"])
        decide(data["tool_name"], data.get("tool_input"), data.get("cwd") or str(ROOT))
        log(tool, "permitido")
        return 0
    except Block as b:
        log(tool, b.rule)
        print(f"Bloqueado por la guardia de seguridad de ModelCut ({b.rule}: {b.reason}). Herramienta: {tool}. "
              "Si es necesario, pide autorización explícita al fundador.", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - falla cerrada
        log(tool, f"ERROR:{type(e).__name__}")
        print(f"Bloqueado por la guardia de seguridad de ModelCut: error interno ({type(e).__name__}); "
              "por seguridad no se permite la operación.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    sys.exit(main())
