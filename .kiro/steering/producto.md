---
inclusion: always
---

# ModelCut — Contexto del producto

> Adaptado de `Kiro/.kiro/steering/producto.md` (proyecto anterior) a ModelCut Emergent, 2026-11-19.

## Qué es ModelCut

Plataforma web SaaS para carpinteros independientes. Integra diseño paramétrico de muebles por módulos, vista 2D/3D, despiece, cantos, herrajes, optimización de cortes, costes, cotización con portal del cliente y CRM, con asistencia de IA híbrida (Gemini Nano en el navegador y Gemini en la nube).

- **Piloto:** Medellín, Colombia (COP, IVA 19 %). Venezuela preparada pero inactiva (`seed.py`, `COUNTRIES`).
- **Idioma actual:** español. **Unidades:** milímetros.
- **Inglés:** requisito del concurso #BuildHybridAI. Decisión: traducir el 100 % de la interfaz, con español como idioma predeterminado (DEV-028, completa desde el 2026-11-27; ver el registro interno de decisiones (no publicado)).

## Usuarios

- Carpintero independiente (móvil, en la visita al cliente) y taller o diseñador (escritorio). Sin experiencia en CAD: la interfaz debe ser guiada y visual.
- Cliente final: portal sin cuenta (`/p/:token`), ve la cotización y responde.
- Administrador de ModelCut (`/admin`).
- El perfil del carpintero es una hipótesis pendiente de validar con usuarios reales.

## Alcance del MVP (decisión del 2026-11-23)

- El MVP para los concursos se enfoca **solo en centros de corte**: el carpintero pide al proveedor las medidas **finales** de cada pieza, lleven o no canto, y el proveedor corta y cantea.
- El centro de corte requiere **milímetros enteros**. Con medidas decimales, ModelCut avisa y no deja crear la orden de fabricación hasta corregirlas; no cambia ninguna medida por su cuenta.
- El modo taller (el carpintero cantea) existe en el código, pero su desarrollo y validación quedan para después del concurso, igual que la precisión por proveedor, las tolerancias del canteado manual y la comparación con Cortecloud (ver el registro interno de decisiones (no publicado)).

## Categorías de muebles

Cocinas, clósets, baños, bibliotecas y módulos personalizados (`backend/engine/parametric.py`, `TEMPLATES`). Nuevas categorías se añaden como plantillas, sin tocar el núcleo.

## Recorrido principal (implementado)

Login → Cliente → Nueva cotización o proyecto → Espacio (medidas, obstáculos, foto, voz) → Diseño 2D/3D → Despiece y plan de corte → Costes → Cotización (PDF, enlace privado, WhatsApp) → Portal del cliente → Orden de fabricación.

## Fuentes de verdad en este repositorio

- Specs en `.kiro/specs/` (motor, vista 3D, preconcurso).
- `README.md` (documentación técnica).

## Reglas de alcance

- No modificar el alcance del producto sin autorización explícita del fundador que dirige el desarrollo.
- No programar funcionalidades no aprobadas, aunque parezcan útiles.
- Diferenciar siempre lo implementado de lo planificado, y las hipótesis de los hechos.
- Ante cualquier duda de alcance, preguntar antes de implementar.
