# Backlog — mejoras secundarias (no implementar sin autorización)

Registradas el 2026-11-19 durante la fase de correcciones previas a los concursos. Ninguna está implementada.
Las reglas de fabricación y los cambios constructivos deben revisarse con el carpintero de referencia antes de considerarse definitivos (marcadas con **[el carpintero de referencia]**).

| # | Mejora | Notas |
|---|--------|-------|
| B01 | Resumen automático y notas privadas por cotización, conservadas como instantánea de su diseño | La cotización ya guarda una instantánea (`snapshot`); faltan el resumen y las notas privadas. |
| B02 | Mejor identificación de cotizaciones y revisiones | Hoy: `COT-0001` + revisión. |
| B03 | Prevención de cotizaciones duplicadas por accidente | P. ej. aviso si ya existe un borrador con el mismo contenido (huella de precios). |
| B04 | Descripciones comerciales más completas generadas por IA | Existe `/ai/quote-text`; depende de activar la IA. |
| B05 | Interpretación avanzada de fotografías y eliminación de objetos mediante instrucciones | |
| B06 | Continuidad de vetas entre frentes de gavetas | **[el carpintero de referencia]** |
| B07 | Redondeo hacia arriba a metros enteros de los cantos para compra | **[el carpintero de referencia]** Hoy: metros × 1,10 de desperdicio, sin redondeo. |
| B08 | Revisión de la estructura de soporte de rodapiés | **[el carpintero de referencia]** |
| B09 | Reglas avanzadas de construcción de torres y módulos | **[el carpintero de referencia]** Incluye la alineación de torres con módulos vecinos (ver `limitaciones-alineacion.md`). |
| B10 | Revisión de HDF y otros materiales | **[el carpintero de referencia]** |
| B11 | Coherencia de herrajes, materiales y topes seleccionados | **[el carpintero de referencia]** |
| B12 | Comprobación de problemas de Cloudflare en producción | Requiere acceso a producción; no se toca en local. |
