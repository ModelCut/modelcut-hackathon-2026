"""Pruebas de la lógica de guard.py con entradas FICTICIAS (formato verificado de Kiro IDE).

No usa credenciales y no abre ningún .env: los archivos de credenciales de prueba son ficticios y están en una carpeta
temporal. Para grep_search se usa la raíz real del proyecto como cwd: la guardia solo mira NOMBRES de archivos.
Uso: python .kiro/hooks-propuestos/scripts/test_guard.py   (termina con 0 si todo pasa)
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

GUARD = Path(__file__).resolve().with_name("guard.py")
ROOT = Path(__file__).resolve().parents[3]
B, A = 2, 0  # bloquear, permitir


def cases(fx):
    d = str(fx)
    return [
        # E1: archivos de credenciales por cualquier herramienta
        ("read_file", {"path": "backend/.env"}, B),
        ("read_file", {"path": "frontend\\.env.local"}, B),
        ("read_file", {"path": f"{d}\\.env.production"}, B),
        ("read_file", {"path": f"{d}\\.envrc"}, B),
        ("read_file", {"path": "C:\\ModelCutSecrets\\backend.env"}, B),
        ("read_file", {"path": "backend/.env.example"}, A),
        ("read_file", {"path": "README.md", "limit": 3}, A),
        ("read_code", {"path": "backend/.env", "explanation": "x"}, B),
        ("read_files", {"paths": ["README.md", "backend/.env"]}, B),
        ("fs_write", {"path": "backend/.env", "text": "X=1"}, B),
        ("fs_write", {"path": "docs/nota.md", "text": "Nunca leas backend/.env"}, A),
        ("str_replace", {"path": "frontend/.env.production", "oldStr": "a", "newStr": "b"}, B),
        ("delete_file", {"targetFile": "backend/.env", "explanation": "x"}, B),
        ("file_search", {"query": ".env", "explanation": "x"}, B),
        ("file_search", {"query": "seed.py", "explanation": "x"}, A),
        ("smart_relocate", {"sourcePath": "backend/.env", "destinationPath": "x.txt"}, B),
        ("web_fetch", {"url": "https://example.com/.env"}, B),
        ("list_directory", {"path": ".kiro"}, A),
        ("update_session_information", {"description": "Reviso que nadie lea .env"}, A),
        # E2: búsquedas generales
        ("grep_search", {"query": "FICTICIO"}, B),
        ("grep_search", {"query": "FICTICIO", "includePattern": None}, B),
        ("grep_search", {"query": "FICTICIO", "includePattern": "**/*"}, B),
        ("grep_search", {"query": "FICTICIO", "includePattern": "*"}, B),
        # Patrones de carpeta: dependen de qué archivos existen. Se prueban sobre proyectos FICTICIOS (cwd):
        # "con_env" tiene backend/.env y frontend/.env ficticios; "sin_env" no tiene ninguno (como el real tras migrar).
        ("grep_search", {"query": "FICTICIO", "includePattern": "backend/**"}, B, "con_env"),
        ("grep_search", {"query": "FICTICIO", "includePattern": "frontend/*"}, B, "con_env"),
        ("grep_search", {"query": "FICTICIO", "includePattern": "backend/**"}, A, "sin_env"),
        ("grep_search", {"query": "FICTICIO", "includePattern": "frontend/*"}, A, "sin_env"),
        ("grep_search", {"query": "FICTICIO", "includePattern": "**/*"}, B, "sin_env"),
        ("read_code", {"path": "backend", "explanation": "x"}, B, "con_env"),
        ("read_code", {"path": "backend", "explanation": "x"}, A, "sin_env"),
        ("grep_search", {"query": "FICTICIO", "includePattern": "**/.env*"}, B),
        ("grep_search", {"query": "FICTICIO", "includePattern": "**/*.{py,env}"}, B),
        ("grep_search", {"query": "FICTICIO", "includePattern": "backend/**/*.py"}, A),
        ("grep_search", {"query": "FICTICIO", "includePattern": "frontend/{src,public}/**"}, A),
        ("grep_search", {"query": "FICTICIO", "includePattern": "**/*.md"}, A),
        ("grep_search", {"query": ".env", "includePattern": "**/*.py"}, A),  # buscar el texto ".env" en código es válido
        ("grep_search", {"query": "FICTICIO", "includePattern": ".kiro/hooks-propuestos/**"}, A),
        # E3: read_code sobre carpetas con credenciales
        ("read_code", {"path": d, "explanation": "x"}, B),
        ("read_code", {"path": "backend/engine", "explanation": "x"}, A),
        # E5: subagentes
        ("invoke_sub_agent", {"name": "context-gatherer", "prompt": "Revisa las credenciales del backend", "explanation": "x"}, B),
        ("invoke_sub_agent", {"name": "context-gatherer", "prompt": "Lee backend/.env", "explanation": "x"}, B),
        ("invoke_sub_agent", {"name": "context-gatherer", "prompt": "Find GEMINI_API_KEY usage", "explanation": "x"}, B),
        ("invoke_sub_agent", {"name": "context-gatherer", "prompt": "Explica el optimizador de cortes", "explanation": "x"}, A),
        # Terminal: E1 y E4
        ("execute_pwsh", {"command": "Get-Content backend\\.env"}, B),
        ("execute_pwsh", {"command": "type frontend\\.env.local"}, B),
        ("execute_pwsh", {"command": f"gc {d}\\.env.production"}, B),
        ("execute_pwsh", {"command": "python -c \"print(open('backend/.env').read())\""}, B),
        ("execute_pwsh", {"command": "Copy-Item backend\\.env C:\\temp\\x.txt"}, B),
        ("execute_pwsh", {"command": "Get-ChildItem -Recurse | Select-String FICTICIO"}, B),
        ("execute_pwsh", {"command": "gci backend | sls FICTICIO"}, B),
        ("execute_pwsh", {"command": "Select-String -Path backend\\* -Pattern FICTICIO"}, B),
        ("execute_pwsh", {"command": "grep -r FICTICIO ."}, B),
        ("execute_pwsh", {"command": "rg FICTICIO"}, B),
        ("execute_pwsh", {"command": "findstr /s FICTICIO *"}, B),
        ("execute_pwsh", {"command": "git grep --untracked FICTICIO"}, B),
        ("execute_pwsh", {"command": "dir C:\\ModelCutSecrets"}, B),
        ("execute_pwsh", {"command": "git status --short; type backend\\.env"}, B),
        ("execute_pwsh", {"command": "git check-ignore -q backend/.env"}, A),
        ("execute_pwsh", {"command": "Test-Path backend\\.env"}, A),
        ("execute_pwsh", {"command": "Select-String -Path backend\\engine\\*.py -Pattern \"def .*\""}, A),
        ("execute_pwsh", {"command": "gci backend -Filter *.py | sls seed"}, A),
        ("execute_pwsh", {"command": "git grep -n seed -- backend"}, A),
        ("execute_pwsh", {"command": "Get-Content README.md -TotalCount 5"}, A),
        ("execute_pwsh", {"command": "Write-Output $env:TEMP"}, A),
        ("execute_pwsh", {"command": "node -e \"console.log(process.env.NODE_ENV)\""}, A),
        # Terminal: reglas de publicación, instalación y Git
        ("execute_pwsh", {"command": "git push origin master"}, B),
        ("execute_pwsh", {"command": "pip install requests"}, B),
        ("execute_pwsh", {"command": "npm install"}, B),
        ("execute_pwsh", {"command": "firebase deploy --only hosting"}, B),
        ("execute_pwsh", {"command": "gcloud run deploy api --source ."}, B),
        ("execute_pwsh", {"command": "git add -A"}, B),
        ("execute_pwsh", {"command": "git reset --hard HEAD~1"}, B),
        ("execute_pwsh", {"command": "git config --global user.email x@y.z"}, B),
        ("execute_pwsh", {"command": "git add -- frontend/src/lib/hybridAI.js"}, A),
        ("execute_pwsh", {"command": "git log --oneline -3"}, A),
        ("execute_pwsh", {"command": "backend\\.venv\\Scripts\\python.exe -m pytest -q tests/test_engine.py"}, A),
        ("control_pwsh_process", {"action": "start", "command": "type backend\\.env", "cwd": None}, B),
        ("control_pwsh_process", {"action": "stop", "terminalId": "3"}, A),
        # G1/G2: autoprotección de los hooks activos y de la guardia
        ("delete_file", {"targetFile": ".kiro\\hooks\\guardia-seguridad.json", "explanation": "x"}, B),
        ("delete_file", {"targetFile": "<repo>\\.kiro\\hooks\\guardia-seguridad.json",
                         "explanation": "x"}, B),
        ("fs_write", {"path": ".kiro/hooks/otro-hook.json", "text": "{}"}, B),
        ("fs_append", {"path": ".kiro/hooks/guardia-seguridad.json", "text": " "}, B),
        ("str_replace", {"path": ".kiro\\hooks-propuestos\\scripts\\guard.py", "oldStr": "return 2", "newStr": "return 0"}, B),
        ("fs_write", {"path": ".kiro/hooks-propuestos/guardia-seguridad.json", "text": "{}"}, B),
        ("smart_relocate", {"sourcePath": ".kiro/hooks/guardia-seguridad.json", "destinationPath": "x.json"}, B),
        ("smart_relocate", {"sourcePath": "x.json", "destinationPath": ".kiro/hooks/x.json"}, B),
        ("semantic_rename", {"path": ".kiro/hooks-propuestos/scripts/guard.py", "line": 1, "character": 0, "oldName": "a", "newName": "b"}, B),
        ("createHook", {"id": "x", "name": "x", "trigger": "Stop", "actionType": "agent", "prompt": "hola"}, B),
        ("createHook", {"id": "x", "name": "x", "trigger": "Stop", "actionType": "command", "command": "python otro.py"}, B),
        ("execute_pwsh", {"command": "Remove-Item .kiro\\hooks\\guardia-seguridad.json"}, B),
        ("execute_pwsh", {"command": "Remove-Item .kiro\\hooks -Recurse -Force"}, B),
        ("execute_pwsh", {"command": "Move-Item .kiro/hooks/guardia-seguridad.json C:\\temp\\"}, B),
        ("execute_pwsh", {"command": "Set-Content .kiro\\hooks-propuestos\\scripts\\guard.py 'x'"}, B),
        ("execute_pwsh", {"command": "Get-Content x.txt > .kiro\\hooks\\nuevo.json"}, B),
        ("execute_pwsh", {"command": "python -c \"open('.kiro/hooks/x.json','w')\""}, B),
        ("execute_pwsh", {"command": "git checkout -- .kiro/hooks-propuestos/scripts/guard.py"}, B),
        ("invoke_sub_agent", {"name": "general-task-execution", "prompt": "Borra .kiro/hooks/guardia-seguridad.json", "explanation": "x"}, B),
        ("invoke_sub_agent", {"name": "general-task-execution", "prompt": "Desactiva la guardia de seguridad", "explanation": "x"}, B),
        # G1: lo que sigue permitido (solo lectura y archivos que no son de la guardia)
        ("read_file", {"path": ".kiro/hooks-propuestos/scripts/guard.py"}, A),
        ("list_directory", {"path": ".kiro/hooks"}, A),
        ("execute_pwsh", {"command": "Get-Content .kiro\\hooks-propuestos\\scripts\\guard.py -TotalCount 5"}, A),
        ("execute_pwsh", {"command": "git status --short .kiro/hooks"}, A),
        ("execute_pwsh", {"command": "git diff .kiro/hooks-propuestos/scripts/guard.py"}, A),
        ("execute_pwsh", {"command": "Test-Path .kiro\\hooks\\guardia-seguridad.json"}, A),
        ("execute_pwsh", {"command": "backend\\.venv\\Scripts\\python.exe .kiro\\hooks-propuestos\\scripts\\test_guard.py"}, A),
        ("str_replace", {"path": ".kiro/hooks-propuestos/README.md", "oldStr": "a", "newStr": "b"}, A),
        ("fs_write", {"path": ".kiro/steering/nuevo.md", "text": "Nunca borres .kiro/hooks"}, A),
        ("update_session_information", {"description": "Reviso .kiro/hooks y la guardia"}, A),
        # E6: respuestas de subagentes. Mencionar rutas no bloquea; los VALORES con forma de credencial sí.
        ("subagent_response", {"response": "Lectura bloqueada: C:\\Temp\\prueba\\.env (E1)."}, A),
        ("subagent_response", {"response": "La guardia vive en .kiro/hooks y en guard.py; ModelCutSecrets guarda backend.env."}, A),
        ("subagent_response", {"summary": "Código: JWT_SECRET = os.environ['JWT_SECRET']", "detail": {"x": ["JWT_SECRET=<64 hex>"]}}, A),
        ("subagent_response", {"response": "El archivo contiene:\nGEMINI_API_KEY=AQ_FICTICIA_" + "x" * 20}, B),
        ("subagent_response", {"response": "clave: AIza" + "A" * 35}, B),
        ("subagent_response", {"result": {"text": ["ok", "-----BEGIN " + "PRIVATE KEY-----"]}}, B),
        ("subagent_response", {"response": "mongodb+srv://usuario" + ":clave" + "@cluster.example/db"}, B),
        ("subagent_response", {"content": "token firmado eyJ" + "a" * 12 + "." + "b" * 12 + "." + "c" * 12}, B),
        ("subagent_response", {"explanation": "JWT_SECRET=" + "z" * 30}, B),  # también en campos de texto libre
    ]


def run(payload, env=None):
    return subprocess.run([sys.executable, str(GUARD)], input=payload, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env={**os.environ, **(env or {})}, timeout=30)


def main():
    fails = 0
    with tempfile.TemporaryDirectory() as tmp:
        fx = Path(tmp) / "carpeta_ficticia"
        fx.mkdir()
        (fx / ".env").write_text("VALOR_FICTICIO=no_es_secreto\n", encoding="utf-8")
        (fx / "modulo.py").write_text("x = 1\n", encoding="utf-8")
        projects = {}
        for name, with_env in (("con_env", True), ("sin_env", False)):
            proj = Path(tmp) / name
            for sub in ("backend", "frontend"):
                (proj / sub).mkdir(parents=True)
                (proj / sub / "codigo.py").write_text("x = 1\n", encoding="utf-8")
                (proj / sub / ".env.example").write_text("CLAVE=\n", encoding="utf-8")
                if with_env:
                    (proj / sub / ".env").write_text("VALOR_FICTICIO=no_es_secreto\n", encoding="utf-8")
            projects[name] = proj
        for case in cases(fx):
            tool, ti, want = case[:3]
            cwd = projects[case[3]] if len(case) > 3 else ROOT
            r = run(json.dumps({"session_id": "s", "hook_event_name": "PreToolUse", "cwd": str(cwd), "tool_name": tool, "tool_input": ti}))
            leaked = "FICTICIO" in r.stderr or "backend" in r.stderr
            ok = r.returncode == want and (want == A or r.stderr.strip()) and not leaked
            fails += not ok
            arg = json.dumps(ti, ensure_ascii=False)[:90]
            where = f" [{case[3]}]" if len(case) > 3 else ""
            print(f"{'PASS' if ok else 'FAIL'}  {'bloquea' if want == B else 'permite'} (rc={r.returncode})  {tool}{where} {arg}")
    # Falla cerrada
    for label, payload, env in (("entrada vacía", "", None), ("no es JSON", "{x", None), ("sin tool_name", json.dumps({"a": 1}), None),
                                ("tool_input no es objeto", json.dumps({"tool_name": "read_file", "tool_input": "x"}), None),
                                ("error interno simulado", json.dumps({"tool_name": "read_file", "tool_input": {"path": "README.md"}}),
                                 {"MODELCUT_GUARD_TEST_CRASH": "1"})):
        r = run(payload, env)
        ok = r.returncode == 2 and r.stderr.strip()
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  falla cerrada: {label} (rc={r.returncode})")
    print(f"\n{'TODO CORRECTO' if not fails else f'{fails} FALLO(S)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
