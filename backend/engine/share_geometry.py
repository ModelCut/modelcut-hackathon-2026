"""Geometría del visor del cliente (enlace compartido). Solo presentación: no cambia ninguna medida.

Es el equivalente en el servidor de `frontend/src/lib/geometry.js` (`toGeometry` / `drawerBoxes`), pero SIN los datos
de taller de cada pieza (medidas de corte, cantos, material, veta): el cliente solo recibe cajas, qué cajas son
puertas o cajones y el recorrido de cada cajón, para poder abrirlos en el visor. Si se cambia la convención de
dibujo de los cajones en geometry.js, hay que cambiarla también aquí (test_portal_public.py lo comprueba).
"""
import re

DOOR_PART = re.compile(r"-door2?$")
DRAWER_FRONT = re.compile(r"-df(\d+)$")
DRAWER_TRAVEL_RATIO = 0.85  # recorrido visual: 85 % del largo de la caja (geometry.js)
DRAWER_BOTTOM_GROOVE = 10   # ranura del fondo del cajón sobre la base de los laterales (geometry.js)


def _r(v):
    return round(float(v), 3)


def _drawers(m: dict):
    parts = m.get("parts") or []

    def find(suffix):
        return next((p for p in parts if str(p.get("id", "")).endswith(suffix)), None)

    fronts = sorted((p for p in parts if p.get("visible") and DRAWER_FRONT.search(str(p.get("id", ""))) and p.get("boxes")),
                    key=lambda p: int(DRAWER_FRONT.search(p["id"]).group(1)))
    if not fronts:
        return [], [], {}
    sides, ends, bottom = find("-dbs"), find("-dbf"), find("-dbb")
    complete = bool(sides and ends and bottom and (sides.get("length") or 0) > 0 and (sides.get("width") or 0) > 0
                    and (sides.get("thickness") or 0) > 0 and (bottom.get("width") or 0) > 0)
    back = next((p for p in parts if p.get("role") == "back" and p.get("visible") and p.get("boxes")), None)
    back_face = (back["boxes"][0][2] + back["boxes"][0][5]) if back else 0
    drawers, boxes, front_index = [], [], {}
    for i, front in enumerate(fronts):
        front_index[front["id"]] = i
        fb = front["boxes"][0]
        key = f"{m['id']}~{i}"
        if not complete:
            drawers.append({"index": i, "key": key, "travel": 0, "complete": False, "fitsDepth": True})
            continue
        bl, bh, dt = float(sides["length"]), float(sides["width"]), float(sides["thickness"])
        bw, bt = float(bottom["width"]), float(bottom.get("thickness") or 3)
        cx = float(m["outer"]["width"]) / 2
        x0 = cx - bw / 2
        y0 = fb[1] + (fb[4] - bh) / 2
        z1 = fb[2]
        z0 = z1 - bl

        def add(p, b):
            boxes.append({"role": p.get("role"), "b": [_r(v) for v in b], "door": False, "drawerIndex": i, "illustrative": True})
        add(sides, [x0, y0, z0, dt, bh, bl])
        add(sides, [x0 + bw - dt, y0, z0, dt, bh, bl])
        add(ends, [x0 + dt, y0, z1 - dt, bw - 2 * dt, bh, dt])
        add(ends, [x0 + dt, y0, z0, bw - 2 * dt, bh, dt])
        add(bottom, [x0, y0 + min(DRAWER_BOTTOM_GROOVE, bh / 4), z0, bw, bt, bl])
        drawers.append({"index": i, "key": key, "travel": round(DRAWER_TRAVEL_RATIO * bl), "complete": True,
                        "fitsDepth": z0 >= back_face - 1e-6})
    return drawers, boxes, front_index


def share_boxes(m: dict):
    """Cajas del módulo para el visor del cliente y lista de cajones. Sin datos de pieza (`part`)."""
    drawers, drawer_boxes, front_index = _drawers(m)
    boxes = []
    for p in m.get("parts") or []:
        if not p.get("visible"):
            continue
        pid = str(p.get("id", ""))
        extra = {"drawerIndex": front_index[pid]} if pid in front_index else {}
        for b in p.get("boxes") or []:
            boxes.append({"role": p.get("role"), "b": b, "door": bool(DOOR_PART.search(pid)), **extra})
    return boxes + drawer_boxes, drawers
