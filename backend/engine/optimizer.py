"""Guillotine cut optimizer respecting grain direction and grain-continuity groups (real, deterministic)."""


def _expand(parts):
    items, groups = [], {}
    for p in parts:
        for q in range(int(p["qty"])):
            it = {"part_id": p["id"], "name": p["name"], "L": p["cut_length"], "W": p["cut_width"],
                  "grain": p.get("grain", "none"), "group": p.get("grain_group"), "order": p.get("group_order", 0), "copy": q}
            if it["grain"] == "width":  # grain runs across part width -> swap so L is along grain
                it["L"], it["W"], it["swapped"] = it["W"], it["L"], True
            if it["group"]:
                groups.setdefault(it["group"], []).append(it)
            else:
                items.append(it)
    return items, groups


def _place(boards, rect, BL, BW, kerf, allow_rot):
    best = None
    for bi, b in enumerate(boards):
        for fi, f in enumerate(b["free"]):
            for rot in ([False, True] if allow_rot else [False]):
                L, W = (rect["W"], rect["L"]) if rot else (rect["L"], rect["W"])
                if L <= f[2] and W <= f[3]:
                    score = min(f[2] - L, f[3] - W)
                    if best is None or score < best[0]:
                        best = (score, bi, fi, rot)
    if best is None:
        return False
    _, bi, fi, rot = best
    b = boards[bi]
    f = b["free"].pop(fi)
    L, W = (rect["W"], rect["L"]) if rot else (rect["L"], rect["W"])
    rect.update({"x": f[0], "y": f[1], "pl": L, "pw": W, "rotated": rot, "board": bi})
    b["placed"].append(rect)
    rl, rw = f[2] - L - kerf, f[3] - W - kerf
    if rl < rw:
        new = [(f[0], f[1] + W + kerf, f[2], rw), (f[0] + L + kerf, f[1], rl, W)]
    else:
        new = [(f[0] + L + kerf, f[1], rl, f[3]), (f[0], f[1] + W + kerf, L, rw)]
    b["free"] += [n for n in new if n[2] > 0 and n[3] > 0]
    return True


def optimize(parts, board_length, board_width, kerf=4, trim=10, strategy="min_waste", min_offcut=200):
    BL, BW = board_length - 2 * trim, board_width - 2 * trim
    items, groups = _expand(parts)
    rects, warnings = [], []
    for it in items:
        rects.append({**it, "allow_rot": it["grain"] == "none", "members": None})
    for gid, members in groups.items():
        members.sort(key=lambda m: m["order"])
        L = sum(m["L"] for m in members) + kerf * (len(members) - 1)
        W = max(m["W"] for m in members)
        rects.append({"part_id": gid, "name": f"Grupo de veta ({len(members)} piezas)", "L": L, "W": W, "allow_rot": False, "members": members, "group": gid})
    key = (lambda r: -(r["L"] * r["W"])) if strategy == "min_waste" else (lambda r: (-r["W"], -r["L"]))
    rects.sort(key=key)
    boards, unplaced = [], []
    for r in rects:
        if not ((r["L"] <= BL and r["W"] <= BW) or (r["allow_rot"] and r["W"] <= BL and r["L"] <= BW)):
            unplaced.append(r)
            msg = f"«{r['name']}» ({r['L']:.0f}×{r['W']:.0f}) no cabe en el tablero {board_length}×{board_width}."
            if r["members"]:
                msg += " No es posible mantener la continuidad de veta: revisa antes del corte definitivo."
            warnings.append({"level": "error", "code": "no_fit", "msg": msg})
            continue
        if not _place(boards, r, BL, BW, kerf, r["allow_rot"]):
            boards.append({"free": [(0, 0, BL, BW)], "placed": []})
            _place(boards, r, BL, BW, kerf, r["allow_rot"])
    out_boards, used_total = [], 0.0
    for i, b in enumerate(boards):
        pieces = []
        for r in b["placed"]:
            if r["members"]:
                off = 0
                for m in r["members"]:
                    pieces.append({"part_id": m["part_id"], "name": m["name"], "x": r["x"] + trim + off, "y": r["y"] + trim, "l": m["L"], "w": m["W"], "rotated": False, "group": r["group"]})
                    off += m["L"] + kerf
            else:
                pieces.append({"part_id": r["part_id"], "name": r["name"], "x": r["x"] + trim, "y": r["y"] + trim, "l": r["pl"], "w": r["pw"], "rotated": r["rotated"], "group": None})
        used = sum(p["l"] * p["w"] for p in pieces)
        used_total += used
        offcuts = [{"x": f[0] + trim, "y": f[1] + trim, "l": f[2], "w": f[3]} for f in b["free"] if f[2] >= min_offcut and f[3] >= min_offcut]
        out_boards.append({"index": i + 1, "pieces": pieces, "used_pct": round(100 * used / (board_length * board_width), 1), "offcuts": offcuts})
    area = len(boards) * board_length * board_width
    return {"strategy": strategy, "board": {"length": board_length, "width": board_width}, "kerf": kerf, "trim": trim,
            "boards_count": len(boards), "boards": out_boards,
            "utilization_pct": round(100 * used_total / area, 1) if area else 0,
            "waste_pct": round(100 - 100 * used_total / area, 1) if area else 0,
            "cuts_estimate": sum(len(b["pieces"]) * 2 for b in out_boards), "warnings": warnings}


def best_of(parts, board_length, board_width, kerf=4, trim=10, priority="min_waste"):
    alts = [optimize(parts, board_length, board_width, kerf, trim, s) for s in ("min_waste", "min_cuts")]
    if priority == "min_cuts":
        best = min(alts, key=lambda a: (a["cuts_estimate"], a["boards_count"]))
    else:
        best = min(alts, key=lambda a: (a["boards_count"], a["waste_pct"]))
    return best, [{"strategy": a["strategy"], "boards_count": a["boards_count"], "waste_pct": a["waste_pct"]} for a in alts]
