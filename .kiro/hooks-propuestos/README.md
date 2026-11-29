# Hooks propuestos de ModelCut (INACTIVOS)

Estos hooks están preparados pero **no activos**. Kiro solo ejecuta los hooks de `.kiro/hooks/`; esta carpeta (`.kiro/hooks-propuestos/`) no la lee. Activar uno requiere autorización explícita del fundador que dirige el desarrollo.

Ningún hook modifica código. Todos usan solo la biblioteca estándar de Python, `backend/.venv` (ya existente) y Node. No instalan nada, no publican y no despliegan.

## Resumen

| Archivo | Disparador | Qué hace | Puede bloquear |
|---|---|---|---|
| `guardia-seguridad.json` | `PreToolUse` en **todas** las herramientas, también las de los subagentes | `scripts/guard.py`: bloquea el acceso a archivos de credenciales y a `C:\ModelCutSecrets`, las búsquedas generales, los subagentes que mencionen secretos o la guardia, las respuestas de subagentes con valores de credenciales, publicar, desplegar, instalar, Git destructivo, commits con credenciales y modificar o desactivar la propia guardia. Falla cerrada | Sí (salida 2) |
| `pruebas-backend.json` | `PostFileSave` en `backend/{engine,routes,pdf,ai,core}/*.py` | `scripts/run_backend_tests.py`: pruebas sin servidor del backend | No |
| `pruebas-frontend.json` | `PostFileSave` en `frontend/src/lib/*.js|mjs` | `scripts/run_frontend_tests.py`: `node --test` sobre `src/**/*.test.mjs` | No |
| `recordatorio-motor.json` | `PreToolUse` en `fs_write`, `str_replace`, `fs_append` | Tipo `agent`: recuerda al agente no tocar `backend/engine/` sin autorización. No ejecuta comandos | No |
| `observador-temporal.json` | `PreToolUse` en todas las herramientas | `scripts/observe_hook.py`: registra solo nombres de herramientas y de campos, nunca valores. Solo para diagnóstico | No |

## Guardia de seguridad (`scripts/guard.py`)

### Entrada
Kiro IDE envía por stdin `{session_id, hook_event_name, cwd, tool_name, tool_input}`. Lo verificó el observador el 2026-11-22. Para bloquear, el script sale con código 2 y pone el motivo en stderr (verificado en vivo).

### Reglas
- **E1, archivos de credenciales:** `.env`, `.env.<variante>`, `.envrc`, `<nombre>.env` y la carpeta `ModelCutSecrets`, en cualquier campo de ruta o argumento (`path`, `paths`, `targetFile`, `sourcePath`, `url`, `command`, `cwd`...). Se permiten `.env.example`, `.env.sample` y `.env.template`.
- **E2, búsquedas generales:** `grep_search` sin `includePattern`, o con un patrón que abarque un archivo de credenciales real del proyecto (solo se miran los nombres) o uno hipotético (`*`, `**/*`...).
- **E3:** `read_code` sobre una carpeta que contiene archivos de credenciales.
- **E4, terminal:** búsquedas de contenido recursivas o con comodines (`gci -Recurse | Select-String`, `gci <carpeta> | sls` sin `-Filter *.ext`, `grep -r`, `rg`, `ag`, `ack`, `findstr /s`, `git grep --untracked/--no-index`, `Select-String -Path <carpeta>\*`).
- **E5:** subagentes cuyo encargo mencione credenciales, secretos, `.env` o variables sensibles.
- **P1–P6:** `git push`, crear repositorios, desplegar, instalar dependencias, `git add -A` / `.`, Git destructivo y `git config`.
- **C1:** `git commit` con un archivo de credenciales o un patrón de credenciales en lo preparado. La revisión es por patrones y **no lee ningún `.env`**.
- **F1–F3, falla cerrada:** entrada vacía, JSON inválido, sin `tool_name`, `tool_input` mal formado, tiempo de lectura agotado o error interno.
- No revisa el texto libre (explicaciones, descripciones, contenido que se escribe), para no bloquear documentación.

### Registro
`%TEMP%\modelcut-hooks\guard.log`: fecha, herramienta y regla. Nunca argumentos ni valores.

### Reglas añadidas el 2026-11-22
- **G1, autoprotección:** se bloquea escribir, editar, borrar, mover o renombrar `.kiro/hooks/`, `guard.py` o `guardia-seguridad.json`. Vale para cualquier herramienta, para cualquier comando que no sea de solo lectura y para los encargos a subagentes. Leer esos archivos sí está permitido.
- **G2:** se bloquea `createHook`. Crear hooks queda reservado al fundador.
- **E6, respuestas de subagentes (`subagent_response`):** no se bloquean por mencionar rutas como `.env`. Antes eso producía un falso positivo de E1. Sí se bloquean si el texto contiene **valores** con forma de credencial (claves de Google, claves privadas, URL de MongoDB con contraseña, líneas `NOMBRE=valor` como las de un `.env`, JWT). Para eso se revisa todo el texto de la respuesta, incluidos los campos de texto libre.
- **Subagentes, verificado en vivo:** la guardia se aplica también a las herramientas que usa un subagente. Una lectura de un `.env` ficticio hecha por `context-gatherer` se bloqueó con E1.

### Límites conocidos
- `subagent_response`: no se sabe si Kiro entrega la respuesta aunque la guardia la bloquee. En la prueba en vivo, una respuesta bloqueada por E1 (antes de la corrección) llegó igualmente al agente principal. E6 podría, por tanto, no impedir del todo la entrega.
- Si Python no arranca o el script tiene un error de sintaxis, Kiro recibe otro código y deja pasar la operación.
- Es un filtro por patrones: no detecta un programa que cargue el `.env` sin nombrarlo, por ejemplo `load_dotenv()` sin ruta. Sacar los secretos del proyecto sigue siendo necesario.
- No se ha probado en vivo con subagentes.
- Las búsquedas necesitan un `includePattern` con extensiones de código, por ejemplo `backend/**/*.py`.
- Cada llamada a una herramienta muestra una tarjeta «Run Command Hook».

## Cómo comprobar (sin activar)

Desde la raíz del proyecto:

1. Guardia con datos ficticios (no usa credenciales ni abre ningún `.env`):
   `backend\.venv\Scripts\python.exe .kiro\hooks-propuestos\scripts\test_guard.py` → `TODO CORRECTO`
2. Observador con datos ficticios:
   `backend\.venv\Scripts\python.exe .kiro\hooks-propuestos\scripts\test_observer.py` → `TODO CORRECTO`
3. Pruebas:
   `backend\.venv\Scripts\python.exe .kiro\hooks-propuestos\scripts\run_backend_tests.py` → `967 passed, 169 xfailed` (desde DEV-025; incluye golden, perfiles, holguras, valores, reglas efectivas, reparto entero, trazabilidad de medidas, bloqueo de la orden con decimales, medidas obligatorias del mueble, conflicto de versiones al guardar y zona de colisión)
   `backend\.venv\Scripts\python.exe .kiro\hooks-propuestos\scripts\run_frontend_tests.py` → `# pass 227` (DEV-028d; las pruebas afectadas del backend se ejecutaron por separado, 483/483, pendiente de la ejecución completa en DEV-028e)

`scripts/scan_secrets.py` compara con los valores de los `.env` en memoria. No usarlo hasta rediseñarlo tras la migración de los secretos.

## Cómo activar (requiere autorización)

1. Preparar antes de activar todo lo que la guardia impediría después, por ejemplo archivos `.env` **ficticios** para las pruebas.
2. Crear el hook con `createHook` o con «Open Kiro Hook UI», copiando el disparador y el comando de `guardia-seguridad.json`. Tiempo límite: 30 s. El cambio tiene efecto inmediato en la sesión. Activar los hooks de uno en uno.
3. Verificar en vivo: un `read_file` de un `.env` ficticio debe bloquearse y un `git status` debe pasar. Revisarlo en `%TEMP%\modelcut-hooks\guard.log`.
4. Con la guardia activa quedan bloqueados: mover o borrar archivos `.env`, tocar `C:\ModelCutSecrets` y **modificar o desactivar la propia guardia** (G1, G2). Las migraciones de secretos se hacen con la guardia desactivada.

## Recuperación manual (solo el fundador)

Con la guardia activa, **ni el agente ni sus subagentes pueden desactivarla, borrarla, editarla ni crear otros hooks** (reglas G1 y G2, verificadas en vivo el 2026-11-22). Si bloquea una operación legítima, o si `guard.py` fallara y lo bloqueara todo, el fundador la desactiva con cualquiera de estas opciones. El efecto es inmediato y no hace falta reiniciar Kiro.

1. **Panel de Kiro:** abrir «Agent Hooks» en la barra lateral de Kiro y desactivar o borrar el hook de la guardia.
2. **PowerShell propia** (no la del agente):
   ```powershell
   Remove-Item "<repo>\.kiro\hooks\guardia-seguridad.json"
   ```
3. **Explorador de archivos:** borrar `.kiro\hooks\guardia-seguridad.json` dentro del proyecto.

Después:
- Comprobar que quedó inactiva: tras cualquier operación del agente, `%TEMP%\modelcut-hooks\guard.log` ya no recibe líneas nuevas.
- Ver qué se bloqueó: en `guard.log`, cada línea indica la fecha, la herramienta y la regla. Nunca guarda argumentos ni valores.
- Corregir la causa en `guard.py` y en `test_guard.py` con la guardia desactivada. Ejecutar `test_guard.py` (resultado esperado: `TODO CORRECTO`) antes de volver a activarla.
- Volver a activarla desde el panel o con `createHook`, mientras esté desactivada.

Si la guardia está activa pero Python no arranca, o `guard.py` tiene un error de sintaxis, Kiro deja pasar las operaciones (falla abierta al arrancar). En ese caso la guardia no protege: desactívala y corrígela.

## Historial
- 2026-11-22: `guard.py` sustituye a `guard_commands.py`, que solo cubría la terminal y fallaba abierta. `test_guard.py` sustituye a `test_hooks.py`. `guardia-seguridad.json` sustituye a `guardia-comandos.json`. Prueba en vivo: bloqueó 8 de 8 accesos ficticios y dejó pasar 9 operaciones normales, con 586 passed y 169 xfailed.
