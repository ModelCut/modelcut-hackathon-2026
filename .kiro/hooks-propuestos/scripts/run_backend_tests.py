"""Ejecuta las pruebas del backend que no necesitan servidor (motor, paridad, cotización, portal, IA).

No modifica código: pytest sin caché (-p no:cacheprovider) y sin archivos .pyc (PYTHONDONTWRITEBYTECODE=1).
Necesita backend/.venv ya creado; no instala nada. Si otra ejecución está en curso (guardados seguidos), sale sin
repetirla. Resultado completo en <temp>/modelcut-hooks/backend-tests.log; resumen por la salida estándar.
Referencia: se actualiza al cerrar DEV-028e (ver estandares-de-desarrollo.md); antes, 967 passed, 169 xfailed (DEV-025). Un XPASS o un FAIL indican un cambio de
comportamiento; un fallo de test_golden_engine.py significa que cambiaría el cálculo de proyectos existentes.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"
PY = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
OUT = Path(tempfile.gettempdir()) / "modelcut-hooks"
LOCK = OUT / "backend-tests.lock"
TESTS = ["test_engine.py", "test_engine_v2.py", "test_corrections_v2.py", "test_interference_v2.py", "test_kiro_parity.py",
         "test_slide_selection.py", "test_hardware_catalog_integrity.py", "test_quote_integrity.py", "test_quote_commercial.py",
         "test_project_prices.py", "test_portal_public.py", "test_ai_service.py",
         # Fase 1 del motor: compatibilidad (golden, paso 1.0), perfiles de cálculo (pasos 1.1-1.3) y holguras (paso 1.5)
         "test_golden_engine.py", "test_calc_profile.py", "test_front_gaps.py",
         # Paso 1.6: valores null o inválidos en reglas de módulo y empresa; reglas efectivas y su origen
         "test_rule_values.py", "test_effective_rules.py",
         # Paso 1.4, parte 1: reparto en milímetros enteros de frentes y entrepaños; 1.4-3: trazabilidad de medidas
         "test_cnc_layout.py", "test_part_measures.py",
         # Fase 2, punto 1: medidas obligatorias del módulo (DEV-020); conflicto de versiones al guardar (DEV-021)
         "test_module_dims.py", "test_save_conflict.py",
         # Zona de intersección en el aviso de colisión (DEV-025); idioma del PDF (DEV-028a)
         "test_collision_zone.py", "test_quote_pdf_lang.py",
         # Mensajes del servidor y textos del sistema con traducción en el frontend (DEV-028b)
         "test_server_messages_i18n.py",
         # Textos del motor (avisos y piezas) traducidos e idioma de la IA del servidor (DEV-028c)
         "test_engine_texts_i18n.py", "test_ai_lang.py",
         # Documentos (PDF, CSV, WhatsApp) en español e inglés y flujo de fabricación (DEV-028d); posición de gavetas (DEV-028e)
         "test_documents_i18n.py", "test_fabrication_flow.py", "test_drawer_position.py",
         # Seguridad de la autenticación (DEV-029a): tokens, Google y recuperación desactivados, sesiones, cookies, CSRF
         "test_auth_security.py",
         # Archivos, aislamiento de clientes y límites (DEV-029b)
         "test_dev029b_security.py",
         # Publicación en internet: PDF, CSV, límite de peticiones, cabeceras, documentación y bloqueo de entrada (DEV-029b)
         "test_publish_security.py",
         # Despliegue en Cloud Run: IP del cliente desde X-Forwarded-For contando proxies desde la derecha
         "test_deploy_proxy.py",
         # Creación de cuentas de demostración y jurados en modelcut_demo (scripts/create_accounts.py)
         "test_create_accounts.py"]
# Excluidas a propósito: necesitan un servidor en marcha y REACT_APP_BACKEND_URL (test_ai_endpoints.py,
# test_hybrid_ai.py, test_modelcut_api.py). No hay otras pruebas excluidas.


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not PY.exists():
        print("No existe backend/.venv: no se ejecutan las pruebas (este hook no instala nada).")
        return 3
    if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 600:
        print("Ya hay una ejecución de las pruebas del backend en curso.")
        return 0
    LOCK.write_text(str(os.getpid()))
    try:
        files = [f"tests/{f}" for f in TESTS if (BACKEND / "tests" / f).exists()]
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([str(PY), "-m", "pytest", "-q", "-n", "0", "-p", "no:cacheprovider", *files], cwd=BACKEND, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        (OUT / "backend-tests.log").write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
        summary = [l for l in r.stdout.splitlines() if l.strip()][-1:] or ["sin salida de pytest"]
        print(f"Pruebas del backend: {summary[0]} (rc={r.returncode})")
        return r.returncode
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
