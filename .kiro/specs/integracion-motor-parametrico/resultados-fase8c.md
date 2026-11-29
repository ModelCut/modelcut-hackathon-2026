# Resultados de la fase 8C — validación comercial de cotizaciones

Fecha: 2026-11-21. Estado: **implementado en backend y frontend; afecta a producción (v1) y a v2.** v2 sigue desactivada. Sin desplegar.

No se tocaron:
- las reglas de fabricación ni la geometría (`parametric.py`, plantillas idénticas al respaldo);
- los catálogos ni los precios registrados;
- las cantidades;
- el optimizador, el visor 3D ni Kiro.

## Reglas

La regla vive en el backend (`engine/quote_checks.py`, funciones puras), que es quien bloquea. Se aplica a las **líneas finales de precio** de la cotización, después de los ajustes manuales (`overrides`), que es lo que llega al cliente.

| Situación | Ejemplos | Efecto |
|-----------|----------|--------|
| **Bloqueo** | Precio unitario negativo en tablero, canto, herraje o encimera; costo negativo en cualquier concepto (servicios o ajuste manual); subtotal o total negativo | No se puede compartir, marcar como enviada, exportar a PDF ni confirmar. Sin confirmación posible. El portal del cliente tampoco la muestra |
| **Incompleto** | Precio de catálogo (tablero, canto, herraje, encimera) en 0, ausente o no válido (texto, NaN, infinito) | Hay que confirmar expresamente: «Entiendo que la cotización puede estar incompleta…». Una vez confirmada, no se vuelve a preguntar mientras no cambie |
| **Sin aviso** | Precios positivos; servicios en 0 (corte, mano de obra, transporte…); línea en 0 ajustada a mano con un costo positivo | Se continúa sin preguntar |

- **Precio 0 legítimo** (por ejemplo, una pieza que aporta el cliente): se permite con la confirmación explícita. No se cambia ningún precio.
- **Servicios en 0:** no se consideran incompletos, porque muchas empresas no cobran algunos y el proyecto los trae en 0 por defecto. Pedir confirmación siempre sería una confirmación innecesaria. Si son negativos, sí bloquean.
- **La confirmación** se guarda en la cotización (`price_confirmation`) con una huella (`fingerprint`) de los conceptos con precio: clave, cantidad, precio unitario, costo, estado, ajuste manual y totales. También queda en el historial (`price_incomplete_confirmed`, con los conceptos).
  - Si al «Actualizar desde el diseño» cambian conceptos o precios, la huella cambia y hay que confirmar de nuevo.
  - Editar textos (título, condiciones…) no la invalida.
  - Una **revisión nueva no hereda la confirmación**.

## Dónde se aplica

| Punto | Antes | Ahora |
|-------|-------|-------|
| `POST /quotes/{id}/share`: «Copiar enlace» y «Enviar por WhatsApp» | Sin validación | Bloqueo o confirmación |
| `POST /quotes/{id}/mark-sent`: «Marcar como enviada» | Sin validación | Bloqueo o confirmación |
| `GET /quotes/{id}/pdf`: exportación | Sin validación | Bloqueo o confirmación |
| `GET /portal/{token}`, `/pdf`, `/logo`, `POST /respond` (cliente) | Sin validación | Solo bloqueo por negativos, con un mensaje sin detalles internos. Cubre cotizaciones compartidas antes de esta fase |
| Nuevos: `GET /quotes/{id}/price-check`, `POST /quotes/{id}/price-confirm` | — | Estado comercial y confirmación (exige `acknowledged: true` y la huella vigente) |

**Siguen disponibles sin restricción:**
- diseño, guardado, edición del borrador;
- «Actualizar desde el diseño», crear revisión, revocar enlace;
- despiece, CSV y etiquetas.

**Órdenes de fabricación:** no se validan aparte. Exigen una cotización aprobada, y solo se aprueba desde el portal, que bloquea los negativos.

**Interfaz** (`QuoteView.jsx`):
- Antes de enlace, WhatsApp, «Sí, la envié» y PDF, se consulta el estado.
- **Bloqueo:** un diálogo con los conceptos afectados y su motivo, botones «Abrir catálogo» y «Costes del proyecto», y la indicación de actualizar la cotización o crear una revisión. No hay botón para continuar.
- **Incompleto:** un diálogo con los conceptos, una casilla de aceptación obligatoria y «Confirmar y continuar».
- Una tarjeta en el panel lateral resume el estado (rojo, ámbar o confirmado) y abre la lista de conceptos.
- Si el backend rechaza porque la comprobación de la pantalla estaba desactualizada, se muestra el diálogo correspondiente en vez de un error genérico.
- El PDF se abre en una pestaña creada en el mismo clic, para que el navegador no la bloquee.

## Cambios en el cálculo (`project_calc.py`)

- Las líneas con precio de catálogo (`board:`, `edge:`, `hw:`, `ct:`) llevan `price_status` (`zero`, `missing`, `invalid`, `negative`) **solo cuando su precio tiene un problema**. Las líneas correctas no cambian.
- Tableros, cantos y encimera leen el precio con el mismo lector que los herrajes (`parse_price`, fase 8B). Un número válido da exactamente el mismo valor. Un texto no numérico **ya no hace fallar la cotización entera**: el costo queda en 0 y la línea se marca `invalid`.
- No se añaden ni quitan avisos del cálculo.

Las cotizaciones guardadas antes de esta fase no tienen `price_status`. Para ellas, un precio de catálogo en 0 cuenta como `zero` y un negativo se detecta por el valor.

## Pruebas

```
test_quote_commercial.py            19/19   (nuevo: 12 de reglas + 7 de rutas reales)
test_hardware_catalog_integrity.py  15/15
test_slide_selection.py             16/16
test_quote_integrity.py             13/13
test_kiro_parity.py                 v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0
                                    v2: 300  PASS=245  XFAIL=55   FAIL=0  XPASS=0
test_corrections_v2.py              19/19
test_interference_v2.py             21/21
test_engine_v2.py                   17/17
test_engine.py                      12/12
Frontend node --test                76/76   (70 anteriores + 6 de priceCheck)
ESLint (QuoteView.jsx, priceCheck.js)  0 mensajes
Compilación de producción (craco build)  NO CONFIRMADA (ver riesgo 7)
build_module v1 frente al respaldo: 924 resultados idénticos; plantillas idénticas; sin __pycache__
```

**Rutas reales.** `test_quote_commercial.py` carga `routes/quotes.py` con sustitutos en memoria de FastAPI, MongoDB, seguridad y PDF; el cálculo de precios es el real. Comprueba:
- precios válidos: compartir, enviar y PDF sin confirmación;
- negativo: rechazo en compartir, enviar, PDF y confirmar, sin tocar la cotización ni sus precios;
- incompleto:
  - 409 en compartir y PDF;
  - la confirmación exige aceptar y la huella vigente;
  - después, PDF, compartir y enviar funcionan sin volver a preguntar;
  - queda en el historial;
- cambio de precios al actualizar: se invalida la confirmación;
- con negativos se puede editar y actualizar; tras corregir, se comparte;
- una revisión nueva no hereda la confirmación;
- portal: una cotización con negativos compartida antes de 8C no se muestra, ni su PDF, ni se aprueba, y el mensaje al cliente no da detalles. Una incompleta ya compartida sigue visible.

**Comparación del cálculo antes y después** (`%TEMP%\mc_p8c_*`; línea de base: fase 8B reconstruida revirtiendo las cuatro líneas):
- **Escenarios:** 108 proyectos = 18 escenarios × 3 juegos de parámetros (completos, parciales, nulos) × v1 y v2, cada uno con las 11 plantillas.
- **Resultado: 0 problemas.**
  - 96 proyectos son idénticos salvo el campo `price_status`.
  - 12 que antes fallaban (tablero o canto con precio de texto) ahora cotizan.
  - Todos los escenarios se clasifican como se esperaba:
    - **bloqueo:** negativos en tablero, canto, herraje, encimera, servicio y ajuste manual, más la mezcla;
    - **incompleto:** 0, nulo, texto y NaN en tablero, canto, herraje y encimera;
    - **sin confirmación:** válidos, válidos como texto y encimera con precio.

**API con MongoDB** (`test_modelcut_api.py`): se actualizó para confirmar antes de compartir. Además comprueba que, con el catálogo inicial (precios 0), el PDF y el enlace se rechazan sin confirmación. **No se pudo ejecutar** aquí, porque no hay servidor ni MongoDB.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/quote_checks.py` | Nuevo: clasificación, huella, `check_quote`, `commercial_gate`, `portal_gate` |
| `backend/engine/project_calc.py` | `parse_price` (general), `_with_status`; tableros, cantos, herrajes y encimera marcan `price_status` |
| `backend/routes/quotes.py` | Validación en `share`, `mark-sent`, `pdf` y portal; `price-check` y `price-confirm`; la revisión no copia la confirmación |
| `frontend/src/lib/priceCheck.js` + `priceCheck.test.mjs` | Nuevo: decisión y textos del diálogo |
| `frontend/src/pages/QuoteView.jsx` | Comprobación antes de enviar, compartir y exportar; diálogos de bloqueo y confirmación; tarjeta de estado |
| `backend/tests/test_quote_commercial.py` | Nuevo, 19 pruebas |
| `backend/tests/test_modelcut_api.py` | Confirmación antes de compartir y comprobación del 409 |

## Riesgos y decisiones para tu revisión

1. **Empresas con el catálogo inicial:** todos los precios son 0 en `seed.py`, así que la primera vez que envíen o exporten cada cotización tendrán que confirmar. Es lo que se pidió. Desaparece al poner precios.
2. **Cotizaciones con negativos ya compartidas** antes de esta fase: el cliente verá «no disponible». Hay que corregir el precio y crear una revisión. Las incompletas ya compartidas siguen visibles: no se pueden «confirmar» después de enviadas sin cambiar el comportamiento del portal.
3. **El PDF interno también se valida**, porque es una exportación. Para revisar una cotización incompleta hay que confirmar antes de ver el PDF. Si prefieres una vista previa interna sin confirmación (con marca de agua, por ejemplo), es un cambio pequeño.
4. **Servicios en 0 no avisan.** Si un servicio en 0 debe contar como incompleto, es un cambio de una línea en `CATALOG_PREFIXES`.
5. **Descuento negativo** (`discount_pct` < 0, un recargo): no se trata como precio negativo. Solo se bloquea si el total queda negativo.
6. **Navegador:** no se probó la interfaz en un navegador real (no hay MongoDB para levantar el backend). La lógica de decisión tiene pruebas unitarias y los archivos cambiados pasan ESLint.
7. **Compilación de producción sin confirmar.**
   - Dos intentos de compilación se ejecutaron a la vez por la inestabilidad del terminal y se interrumpieron.
   - Después, el terminal dejó de ejecutar comandos.
   - `frontend/build/` quedó vacío (solo `brand/` y `manifest.json`): **hay que volver a compilar** antes de usar esa carpeta.
   - Comando:

     ```
     cd frontend
     $env:REACT_APP_BACKEND_URL='http://localhost:8001'; $env:CI='false'; $env:GENERATE_SOURCEMAP='false'
     node node_modules\@craco\craco\dist\bin\craco.js build
     ```

## Estado

Fase 8C terminada. Sigue pendiente de la auditoría de herrajes: H8-03 a H8-14.
