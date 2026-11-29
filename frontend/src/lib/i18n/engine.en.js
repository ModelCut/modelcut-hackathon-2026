// DEV-028c: textos que genera el motor de fabricación (backend/engine), traducidos al mostrarlos. El motor no cambia.
// El objeto es JSON estricto: backend/tests/test_engine_texts_i18n.py comprueba que cada nombre de pieza y cada aviso
// del motor (también los de la foto golden) tiene traducción completa.
// - parts / functions: nombre y función de cada pieza (texto exacto del motor). "Fondo" es aquí la pieza (back panel),
//   no la medida (depth): por eso no se usa el diccionario general.
// - part_patterns: nombres con número ("Frente cajón 2", "Lateral 2" en los avisos, grupos de veta).
// - cost_patterns (DEV-028d): conceptos de coste que arma el motor (project_calc: tableros, cantos, herrajes, encimera);
//   se aplica solo el primero que coincida (costLabel en lib/i18n.js). Los servicios y grupos son frases exactas (en.js).
// - patterns: [expresión, banderas, plantilla]. $1…: valor tal cual; {t1}: t(); {s1}: texto predeterminado de ModelCut
//   (sysText: plantillas, catálogo genérico); {p1}: nombre de pieza; {pl1}: lista de piezas separadas por coma;
//   {l1}: lista de textos t() separados por coma. Lo que no coincide queda como está (nombres del usuario).
export const ENGINE_EN = {
  "parts": {
    "Lateral": "Side panel", "Base": "Bottom", "Techo": "Top", "Fondo": "Back panel", "Estante": "Shelf", "Tubo colgador": "Hanging rail",
    "Lateral cajón": "Drawer side", "Frente/trasera interior cajón": "Drawer inner front/back", "Fondo cajón": "Drawer bottom",
    "Zócalo": "Plinth", "Travesaño superior delantero": "Front top rail", "Travesaño superior trasero": "Rear top rail",
    "Travesaño superior": "Top rail", "Frente cajón": "Drawer front", "Puerta inferior": "Lower door", "Repisa de nicho": "Niche shelf",
    "Puerta": "Door", "Puerta superior": "Upper door"
  },
  "functions": {
    "Lateral izquierdo/derecho": "Left/right side", "Base del cuerpo": "Carcass bottom", "Techo del cuerpo": "Carcass top",
    "Fondo ranurado": "Grooved back panel", "Estante regulable": "Adjustable shelf", "Barra de colgar (no se corta en tablero)": "Hanging rod (not cut from board)",
    "Caja de cajón": "Drawer box", "Fondo de cajón": "Drawer bottom", "Zócalo frontal": "Front plinth", "Amarre superior (encimera)": "Top rail (countertop)",
    "Fondo clavado/atornillado": "Nailed/screwed back panel", "Frente de cajón": "Drawer front", "Puerta abatible": "Hinged door",
    "Base de hueco electrodoméstico": "Appliance niche base"
  },
  "part_patterns": [
    ["^Grupo de veta \\((\\d+) piezas\\)$", "", "Grain group ($1 parts)"],
    ["^(.+) (\\d+)$", "", "{p1} $2"]
  ],
  "patterns": [
    ["Perfil de cálculo «([^»]+)» desconocido: se usa el cálculo original \\(([^)]+)\\)\\.", "g", "Unknown calculation profile “$1”: the original calculation is used ($2)."],
    ["«([^»]+)» sale del módulo \\(eje ([^)]+)\\)\\.", "g", "“{p1}” goes outside the module (axis $2)."],
    ["«([^»]+)» y «([^»]+)» se superponen \\(([^)]+) mm\\)\\.", "g", "“{p1}” and “{p2}” overlap ($3 mm)."],
    ["«([^»]+)» \\(([^)]+)\\) no cabe en el tablero (\\S+?)\\.(?= |$)", "g", "“{p1}” ($2) does not fit on the board $3."],
    ["No es posible mantener la continuidad de veta: revisa antes del corte definitivo\\.", "g", "Grain continuity cannot be kept: check before the final cut."],
    ["Medidas demasiado pequeñas para el espesor del tablero\\.", "g", "Measurements too small for the board thickness."],
    ["Medidas exteriores con decimales \\(([^)]+?), zócalo ([^)]+)\\): se conservan, pero algunas piezas pueden quedar con decimales\\. La fabricación es en milímetros enteros\\.", "g", "Outer measurements with decimals ($1, plinth $2): they are kept, but some parts may end up with decimals. Manufacturing is in whole millimeters."],
    ["Cantos aplicados en taller: falta el espesor del canto (de frentes|del cuerpo) en el catálogo\\. No se puede calcular la medida de corte de: (.+?)\\.$", "", "Edge banding applied in the workshop: the thickness of the {t1} edge banding is missing in the catalog. The cut size cannot be calculated for: {pl2}."],
    ["Canto sin grosor conocido: se usa ([\\d.,]+) mm\\.", "g", "Edge banding with unknown thickness: $1 mm is used."],
    ["Medidas con más de 3 decimales redondeadas a 0,001 mm: (.+?)\\.$", "", "Measurements with more than 3 decimals rounded to 0.001 mm: {pl1}."],
    ["Herraje pendiente: soportes para (\\d+) estante\\(s\\) regulable\\(s\\)\\.", "g", "Pending hardware: supports for $1 adjustable shelf(s)."],
    ["Herraje pendiente: fijaciones de las uniones del cuerpo\\.", "g", "Pending hardware: fasteners for the carcass joints."],
    ["Herraje pendiente: clavos o tornillos del fondo clavado\\.", "g", "Pending hardware: nails or screws for the nailed back panel."],
    ["Herraje pendiente: herrajes de suspensión del mueble colgado a ([\\d.,]+) mm\\.", "g", "Pending hardware: hanging hardware for the cabinet hung at $1 mm."],
    ["Cantidad y tipo sin regla verificada \\(validaciones-carpintero\\.md V10\\); no se incluye en la cotización\\.", "g", "Quantity and type without a verified rule (validaciones-carpintero.md V10); not included in the quote."],
    ["Estante de ([\\d.,]+) mm con ([\\d.,]+) mm puede flectar\\. Considera un divisor\\.", "g", "A $1 mm shelf made of $2 mm board may sag. Consider a divider."],
    ["Estante de ([\\d.,]+) mm: recomendable divisor central o refuerzo\\.", "g", "$1 mm shelf: a central divider or reinforcement is recommended."],
    ["Corredera de ([\\d.,]+) mm no cabe en profundidad útil ([\\d.,-]+) mm\\.", "g", "A $1 mm slide does not fit in the usable depth of $2 mm."],
    ["Los ([\\d.,]+) mm de corredera vienen de la configuración \\(slide_length\\), no de datos del fabricante\\.", "g", "The $1 mm slide length comes from the settings (slide_length), not from manufacturer data."],
    ["Los ([\\d.,]+) mm de corredera son el valor predeterminado del motor, no un dato verificado del fabricante: (no hay corredera asignada|la corredera asignada no existe en el catálogo|la corredera asignada no tiene longitudes en sus especificaciones)\\.", "g", "The $1 mm slide length is the engine default, not verified manufacturer data: {t2}."],
    ["Frentes de cajón de ([\\d.,]+) mm: muy bajos para la caja\\.", "g", "$1 mm drawer fronts: too low for the box."],
    ["Puerta de ([\\d.,]+) mm de ancho: considera dividir en más puertas\\.", "g", "$1 mm wide door: consider splitting it into more doors."],
    ["«([^»]+)» tiene una medida nula o negativa \\(([^)]+) mm\\)\\.", "g", "“{p1}” has a zero or negative measurement ($2 mm)."],
    ["Entrepaño\\(s\\) ([\\d, ]+) dentro del nicho del electrodoméstico \\(de ([\\d.,]+) a ([\\d.,]+) mm\\)\\. Reparto alrededor del nicho pendiente de definir\\.", "g", "Shelf(s) $1 inside the appliance niche (from $2 to $3 mm). Distribution around the niche to be defined."],
    ["El fondo entra ([\\d.,-]+) mm en una ranura de ([\\d.,-]+) mm: la inserción debe estar entre 0 y la profundidad de la ranura\\.", "g", "The back panel goes $1 mm into a $2 mm groove: the insertion must be between 0 and the groove depth."],
    ["(\\d+) entrepaños de ([\\d.,]+) mm \\(([\\d.,]+) mm\\) no caben en ([\\d.,-]+) mm de alto libre\\.", "g", "$1 shelves of $2 mm ($3 mm) do not fit in $4 mm of free height."],
    ["(\\d+) entrepaños de ([\\d.,]+) mm no caben en ([\\d.,-]+) mm de alto libre\\.", "g", "$1 shelves of $2 mm do not fit in $3 mm of free height."],
    [": la (bisagra|corredera|manija|pata) asignada \\(«([^»]+)»\\) no existe en el catálogo\\. (\\d+) unidad\\(es\\) quedan fuera de la cotización, que está incompleta\\.", "g", ": the assigned {t1} (“$2”) does not exist in the catalog. $3 unit(s) are left out of the quote, which is incomplete."],
    ["^El herraje «([^»]+)» (no tiene precio|tiene precio 0|tiene un precio no válido|tiene un precio negativo) \\((\\d+) unidad\\(es\\) en (\\d+) mueble\\(s\\)\\): (su costo se registra tal cual|su costo no está incluido)\\. La cotización está incompleta hasta configurar su precio en el catálogo\\.$", "", "The hardware item “{s1}” {t2} ($3 unit(s) in $4 cabinet(s)): {t5}. The quote is incomplete until its price is set in the catalog."],
    [": el despiece lleva (\\d+) patas, pero (no hay ninguna pata asignada en los herrajes|la pata asignada no existe en el catálogo)\\. La cotización no incluye su costo y está incompleta\\.", "g", ": the cut list includes $1 legs, but {t2}. The quote does not include their cost and is incomplete."],
    [": ninguna longitud de «([^»]+)» cabe \\(([^)]+) mm\\)\\. Límite ([\\d.,-]+) mm: el menor entre la profundidad útil \\(([\\d.,-]+) mm\\) y el fondo menos (\\d+) mm \\(([\\d.,-]+) mm\\)\\.", "g", ": no length of “{s1}” fits ($2 mm). Limit $3 mm: the lower of the usable depth ($4 mm) and the depth minus $5 mm ($6 mm)."],
    [" Se usa el valor heredado\\.", "g", " The inherited value is used."],
    ["^El material «([^»]+)» no tiene precio configurado\\.$", "", "The material “{s1}” has no price set."],
    ["^([\\d.,]+) m de canto sin tipo asignado\\.$", "", "$1 m of edge banding without an assigned type."],
    [": falta ([a-z, ]+?) o no es un número\\. Escribe la medida del mueble; mientras tanto no se calcula su despiece\\.", "g", ": {l1} is missing or is not a number. Enter the cabinet measurement; meanwhile its cut list is not calculated."],
    [": corredera sin especificaciones verificadas; se usa la holgura del perfil\\.", "g", ": slide without verified specifications; the profile clearance is used."],
    ["^(.+?) supera el ancho disponible \\(([^)]+) mm\\)\\.$", "", "{s1} exceeds the available width ($2 mm)."],
    ["^(.+?) supera la altura disponible\\.$", "", "{s1} exceeds the available height."],
    [": falta material «(carcass|back|front|drawer)»\\.", "g", ": missing {t1} material."],
    [": medidas con decimales en (.+?)( y otras)?\\. El centro de corte trabaja en milímetros enteros: corrige estas medidas; mientras tanto no se puede crear la orden de fabricación\\.", "g", ": measurements with decimals in {pl1}{t2}. The cutting center works in whole millimeters: fix these measurements; meanwhile the manufacturing order cannot be created."],
    ["^(.+?) coincide con «([^»]+)»\\. Verifica en obra\\.$", "", "{s1} overlaps “{t2}”. Check on site."],
    ["^Colisión entre «(.+)» y «(.+)»\\.$", "", "Collision between “{s1}” and “{s2}”."],
    [": sin (bisagra|corredera) seleccionada\\.", "g", ": no {t1} selected."],
    ["^([^:«»]+): ", "", "{s1}: "]
  ],
  "cost_patterns": [
    ["^Encimera (\\S*) — ([\\d.,]+) m$", "", "Countertop {t1} — $2 m"],
    ["^(.+) — (\\d+) tablero\\(s\\)$", "", "{s1} — $2 board(s)"],
    ["^(.+) — ([\\d.,]+) m$", "", "{s1} — $2 m"],
    ["^(.+) × (\\d+)$", "", "{s1} × $2"]
  ]
};
