// DEV-028b: textos predeterminados que crea ModelCut (backend/seed.py, plantillas del motor, etapas de la orden de
// fabricación). Se guardan como datos; al mostrarlos se traducen solo mientras conserven el valor original (sysText en
// lib/i18n.js). Si el carpintero los cambió, se respeta su texto. Los nombres comerciales que escriba el usuario no se
// traducen. El objeto es JSON estricto: backend/tests/test_server_messages_i18n.py comprueba que coincide con el backend.
export const SYSTEM_TEXTS = {
  "pipeline_stages": ["Cliente potencial", "Visita programada", "Medición realizada", "Diseño en preparación", "Cotización enviada",
    "En negociación", "Cotización aprobada", "Anticipo recibido", "Fabricación", "Instalación", "Entrega", "Seguimiento posventa"],
  "payment_methods": ["Transferencia", "Efectivo", "Nequi", "Daviplata", "Pago móvil", "Efectivo (divisas)", "Zelle"],
  "plans": ["Gratuito", "Intermedio", "Profesional"],
  "materials": ["Melamina Blanco 18 mm", "Melamina Gris Grafito 18 mm", "Melamina Negro Mate 18 mm", "Melamina Roble Claro 18 mm",
    "Melamina Nogal 18 mm", "Melamina Blanco 15 mm", "MDF Crudo 15 mm", "HDF Blanco 3 mm (fondos)", "Triplex 9 mm (fondos)"],
  "edgebands": ["Canto PVC Blanco 0.45 mm", "Canto PVC Blanco 2 mm", "Canto PVC Roble Claro 1 mm", "Canto PVC Nogal 1 mm"],
  "hardware": ["Bisagra cazoleta 35 mm recta", "Corredera telescópica 450 mm (par)", "Manija barra 128 mm", "Pata niveladora plástica", "Sistema push"],
  "templates": ["Mueble bajo con puertas", "Cajonera baja", "Mueble de fregadero", "Mueble esquinero bajo", "Mueble superior",
    "Torre de electrodomésticos", "Módulo abierto / biblioteca", "Módulo de clóset", "Zapatero", "Mueble suspendido (baño)", "Módulo personalizado"],
  "manufacturing_stages": ["Compra de materiales", "Corte", "Canteado", "Mecanizado", "Armado", "Control de calidad", "Transporte", "Instalación", "Entrega"]
};
