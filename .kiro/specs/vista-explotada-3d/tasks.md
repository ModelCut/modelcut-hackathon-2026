# Tareas: vista explotada 3D

Estado al 2026-11-19.

- [x] 1. Revisar el estado de ambos proyectos. Emergent no tiene git ni vista explotada previa; Kiro tiene `vista.ts` con la lógica.
- [x] 2. Respaldo de Emergent: copia de 159 archivos en `..\ModelCut Emergent respaldo 2026-11-19`, verificada por hash SHA-256 (0 diferencias). No hay credenciales en el proyecto (solo `.env.example`).
- [x] 3. Funciones puras `explodedView.js` (explosión, interior, puertas, desplazamiento entre módulos, animación).
- [x] 4. Marca `door` en `toGeometry`.
- [x] 5. `Viewer3D.jsx`: escena animada y piezas colocadas con `placeBox`.
- [x] 6. Controles en `Editor.jsx`: deslizador, «Separar piezas / Ensamblar», «Interior» y «Puertas».
- [x] 7. Pruebas unitarias de las funciones puras.
- [ ] 8. Verificación visual en navegador (clóset, cocina, baño; con y sin WebGL). Pendiente: `frontend/node_modules` no está instalado.
- [ ] 9. Reencuadre automático de cámara y selección de pieza con medidas (fuera de esta entrega).
- [ ] 10. Controles en el portal del cliente (requiere decidir si se muestran al cliente; no se hizo).

## Resultados de las pruebas

| Prueba | Resultado |
|---|---|
| `node --test src/lib/explodedView.test.mjs` (desde `frontend`) | 12 de 12 aprobadas |
| `backend/tests/test_engine.py`, 12 pruebas, ejecutadas con un arnés en línea porque `pytest` no está instalado | 12 de 12 aprobadas |
| Sintaxis JSX de `Viewer3D.jsx`, `Editor.jsx`, `explodedView.js` y `geometry.js` con el esbuild de Kiro (solo lectura, sin generar archivos) | sin errores |
| `test_modelcut_api.py`, `test_ai_endpoints.py`, `test_hybrid_ai.py` | no ejecutadas: requieren servidor, MongoDB y credenciales |
| `yarn build` y pruebas de Jest del frontend | no ejecutadas: falta instalar dependencias |
