# Resultados de la fase 8D — estabilización técnica

Fecha: 2026-11-21. **No se modificó código en esta fase.** No se añadieron funcionalidades ni se cambiaron reglas, cantidades o precios. v2 sigue desactivada. Sin desplegar.

## Resumen

| Punto | Estado |
|-------|--------|
| 1. Procesos de compilación anteriores | **Encontrados y reportados.** Dos compilaciones encoladas en la sesión anterior se ejecutaron solapadas al empezar esta fase (ver abajo) |
| 2. Compilación de producción única | **Compila** ("Compiled successfully", EXIT=0), pero **no como compilación única limpia**: el resultado salió del solapamiento. Falta repetirla sola |
| 3. Errores de compilación | Ninguno. Sin correcciones |
| 4. Iniciar el frontend | **Pendiente** (no verificado) |
| 5. Flujo comercial en la interfaz | **Pendiente** (no verificado en navegador; sin MongoDB) |
| 6. Pruebas de regresión | **Aprobadas sobre el código actual**, en la ejecución de la fase 8C (08:21); no se repitieron en 8D |
| 7. Pendientes | Ver la lista final |

## 1. Procesos de compilación

El terminal de esta sesión es inestable: los comandos se encolan y se ejecutan minutos después, o no se ejecutan. La lista de procesos (`Win32_Process`, escrita por `%TEMP%\mc_p8d_procs.py`) mostró:

| PID | Proceso | Inicio | Qué es |
|-----|---------|--------|--------|
| 1724 | node.exe | 06:29 | Adobe Creative Cloud. Ajeno al proyecto |
| 14084, 18200 | python.exe | 08:32:03 | `mc_build8c.py`: compilación encolada en la fase 8C |
| 16848, 17028 | node.exe | 08:32:04 | `craco build` lanzado por ese script |

El informe de compilación (`%TEMP%\mc_build8c2.txt`) se reescribió con "EN CURSO desde 08:32:39". Eso indica **una segunda compilación encolada que arrancó 35 s después, mientras la primera seguía en curso.** Las dos venían de comandos de la sesión anterior que el terminal ejecutó con retraso. **No se lanzó ninguna compilación nueva en esta fase.**

Esto incumple la regla "no ejecutar compilaciones simultáneas". No fue intencionado, pero es un hecho y se informa.

No se pudo confirmar al final que no quedara ningún proceso. Los últimos comandos del terminal no llegaron a ejecutarse, así que la lista de procesos no se actualizó.

## 2. Resultado de la compilación

```
EXIT=0 segundos=47
Compiled successfully.
File sizes after gzip:
The project was built assuming it is hosted at /.
```

Comprobaciones hechas con las herramientas de archivos (sin terminal):
- `frontend/build/` contiene `index.html`, `asset-manifest.json`, `static/css/main.97aa3edf.css` y `static/js/main.804f8823.js`.
- El paquete JS contiene el código de la fase 8C: las llamadas a `/quotes/{id}/price-check` y `price-confirm` y los diálogos de precio. Se compiló el código actual.

**Valor de esta evidencia:**
- **Sí demuestra** que el código actual compila sin errores. No hay ningún error que corregir.
- **No demuestra** que `frontend/build/` sea íntegro: dos compilaciones escribieron a la vez en la misma carpeta. Se debe repetir una compilación única antes de usarla.

## 3. Correcciones

Ninguna. No hubo errores de compilación.

## 6. Pruebas de regresión

No se repitieron en 8D. El terminal no ejecutaba comandos de forma fiable, y no ha cambiado código desde la última ejecución.

**Última ejecución:** 2026-11-21, 08:21:53 a 08:22:01, con el código actual. `QuoteView.jsx` se modificó por última vez a las 08:09; el último cambio de pruebas fue anterior a esa ejecución.

```
test_quote_commercial.py            19/19
test_hardware_catalog_integrity.py  15/15
test_slide_selection.py             16/16
test_quote_integrity.py             13/13
test_kiro_parity.py                 v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0
                                    v2: 300  PASS=245  XFAIL=55   FAIL=0  XPASS=0
test_corrections_v2.py              19/19
test_interference_v2.py             21/21
test_engine_v2.py                   17/17
test_engine.py                      12/12
Frontend node --test                76/76
ESLint (QuoteView.jsx, priceCheck.js)  0 mensajes
build_module v1 frente al respaldo: 924 resultados idénticos
```

Las rutas comerciales están cubiertas por `test_quote_commercial.py`, que ejecuta el código real de `routes/quotes.py` con sustitutos en memoria. Comprueba:
- **Negativo:** bloqueo en compartir, enviar, PDF y confirmar.
- **Cero:** confirmación obligatoria.
- **Válidos:** sin confirmación.
- **Una sola confirmación:** no se vuelve a preguntar mientras no cambien los precios, y se invalida si cambian.
- **Portal:** bloquea las cotizaciones con negativos.

El caso "faltante" (`null`) está cubierto en las pruebas de reglas (`test_zero_missing_invalid_are_incomplete_per_category`) y en la comparación del cálculo de la fase 8C. **No está en la prueba de rutas**, que usa precio 0.

## 7. Pendientes (no aprobados)

| Prueba | Por qué no se hizo | Cómo hacerla |
|--------|--------------------|--------------|
| Compilación de producción **única y limpia** | Las dos compilaciones encoladas se solaparon; el terminal dejó de ejecutar comandos | Comando A, sin otra compilación en marcha |
| Iniciar el frontend (`craco start`) | Terminal inestable; no se pudo comprobar que no hubiera procesos | Comando B y abrir http://localhost:3000 |
| Flujo en el navegador: negativo (bloqueo), cero (confirmación), faltante (confirmación), válidos (sin aviso) | Sin MongoDB, el backend real no arranca; tampoco hay navegador automatizado | Con backend y MongoDB: catálogo con precios de prueba, crear cotización, pulsar PDF, "Copiar enlace" y "Enviar por WhatsApp" en cada caso |
| PDF real (ReportLab), enlace compartido y WhatsApp en la interfaz | ReportLab y FastAPI no están instalados aquí; sin backend real | Igual que la anterior |
| `test_modelcut_api.py` (actualizado en 8C) | Necesita servidor y MongoDB | `pytest backend/tests/test_modelcut_api.py` con `REACT_APP_BACKEND_URL`, `ADMIN_EMAIL` y `ADMIN_PASSWORD` |
| Lista final de procesos limpia | El terminal no ejecutó la última comprobación | Comando C |

**Comandos** (PowerShell, cada uno solo y en orden):

```powershell
# C. Comprobar que no hay compilaciones ni servidores de desarrollo
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'craco' } | Select-Object ProcessId, CommandLine

# A. Compilación única
cd "<repo>\frontend"
Remove-Item node_modules\.cache\.eslintcache -ErrorAction SilentlyContinue
$env:REACT_APP_BACKEND_URL='http://localhost:8001'; $env:CI='false'; $env:GENERATE_SOURCEMAP='false'
node node_modules\@craco\craco\dist\bin\craco.js build

# B. Servidor de desarrollo (en una terminal aparte; Ctrl+C para parar)
$env:REACT_APP_BACKEND_URL='http://localhost:8001'
node node_modules\@craco\craco\dist\bin\craco.js start
```

## Archivos

- **Creados en esta fase:** este documento y el script de diagnóstico `%TEMP%\mc_p8d_procs.py` (fuera del proyecto).
- **Código, pruebas y catálogos:** sin cambios.
