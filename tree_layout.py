from collections import deque


def compute_generations(persons, partnerships):
    if not persons:
        return []

    person_map = {p["id"]: p for p in persons}
    children_map = {p["id"]: [] for p in persons}
    partners_map = {p["id"]: [] for p in persons}

    for p in persons:
        if p.get("father_id") in children_map:
            children_map[p["father_id"]].append(p["id"])
        if p.get("mother_id") in children_map:
            children_map[p["mother_id"]].append(p["id"])

    for part in partnerships:
        p1, p2 = part["person1_id"], part["person2_id"]
        if p1 in partners_map and p2 in partners_map:
            partners_map[p1].append(p2)
            partners_map[p2].append(p1)

    generation = {}
    for start_id in person_map:
        if start_id in generation:
            continue
        generation[start_id] = 0
        queue = deque([start_id])

        while queue:
            curr = queue.popleft()
            g = generation[curr]

            curr_p = person_map[curr]
            for par_id in (curr_p.get("father_id"), curr_p.get("mother_id")):
                if par_id and par_id in person_map and par_id not in generation:
                    generation[par_id] = g - 1
                    queue.append(par_id)

            for child_id in children_map[curr]:
                if child_id not in generation:
                    generation[child_id] = g + 1
                    queue.append(child_id)

            for partner_id in partners_map[curr]:
                if partner_id not in generation:
                    generation[partner_id] = g
                    queue.append(partner_id)

    min_gen = min(generation.values())
    for p in persons:
        p["generation"] = generation[p["id"]] - min_gen

    return persons


def compute_tree_layout(
    persons,
    partnerships,
    card_w=160.0,
    card_h=64.0,
    gap_x=36.0,
    partner_gap=16.0,
    row_h=150.0,
    center_forest=True,
):
    if not persons:
        return {
            "persons": [],
            "partnerships": [],
            "positions": {},
            "dimensions": {
                "card_w": card_w,
                "card_h": card_h,
                "gap_x": gap_x,
                "partner_gap": partner_gap,
                "row_h": row_h,
            },
        }

    compute_generations(persons, partnerships)

    person_map = {p["id"]: p for p in persons}
    partner_map = {p["id"]: [] for p in persons}
    for pt in partnerships:
        p1, p2 = pt["person1_id"], pt["person2_id"]
        if p1 in partner_map and p2 in partner_map:
            partner_map[p1].append(p2)
            partner_map[p2].append(p1)

    placed = set()
    pos = {}

    def get_unit(p):
        partners = [
            person_map[pid]
            for pid in partner_map.get(p["id"], [])
            if pid in person_map and pid not in placed
        ]
        return [p] + partners

    def measure_unit(p, visited):
        unit = [u for u in get_unit(p) if u["id"] not in visited]
        for u in unit:
            visited.add(u["id"])

        unit_w = len(unit) * card_w + max(0, len(unit) - 1) * partner_gap

        kids = []
        for child in persons:
            if child["id"] in visited:
                continue
            if any(
                child.get("father_id") == u["id"] or child.get("mother_id") == u["id"]
                for u in unit
            ):
                kids.append(child)

        kids.sort(key=lambda x: x.get("birth_year") or 9999)

        if not kids:
            return {"unit": unit, "kids": [], "width": unit_w}

        kid_trees = []
        kids_total_w = 0.0
        for k in kids:
            if k["id"] not in visited:
                kt = measure_unit(k, visited)
                kid_trees.append(kt)
                kids_total_w += kt["width"]

        if len(kid_trees) > 1:
            kids_total_w += (len(kid_trees) - 1) * gap_x

        return {
            "unit": unit,
            "kids": kid_trees,
            "width": max(unit_w, kids_total_w),
        }

    def layout_tree(tree, left_x):
        unit = tree["unit"]
        kids = tree["kids"]
        unit_w = len(unit) * card_w + max(0, len(unit) - 1) * partner_gap

        if not kids:
            cx = left_x + (tree["width"] - unit_w) / 2.0
            for u in unit:
                pos[u["id"]] = {"x": cx, "y": u["generation"] * row_h}
                placed.add(u["id"])
                cx += card_w + partner_gap
            return

        kids_total_w = sum(kt["width"] for kt in kids) + (len(kids) - 1) * gap_x
        kid_start_x = left_x + (tree["width"] - kids_total_w) / 2.0

        for kt in kids:
            layout_tree(kt, kid_start_x)
            kid_start_x += kt["width"] + gap_x

        first_kid_unit = kids[0]["unit"]
        last_kid_unit = kids[-1]["unit"]
        first_kid_x = pos[first_kid_unit[0]["id"]]["x"]
        last_kid_right_x = pos[last_kid_unit[-1]["id"]]["x"] + card_w
        kids_center_x = (first_kid_x + last_kid_right_x) / 2.0

        parent_start_x = kids_center_x - unit_w / 2.0
        for u in unit:
            pos[u["id"]] = {"x": parent_start_x, "y": u["generation"] * row_h}
            placed.add(u["id"])
            parent_start_x += card_w + partner_gap

    roots = sorted(
        [p for p in persons if not p.get("father_id") and not p.get("mother_id")],
        key=lambda x: (x["generation"], x.get("birth_year") or 9999),
    )

    visited_measure = set()
    forest = []
    for r in roots:
        if r["id"] not in visited_measure:
            forest.append(measure_unit(r, visited_measure))

    for p in persons:
        if p["id"] not in visited_measure:
            forest.append(measure_unit(p, visited_measure))

    total_forest_w = (
        sum(t["width"] for t in forest)
        + max(0, len(forest) - 1) * (gap_x * 1.5)
    )
    cur_x = (-total_forest_w / 2.0) if center_forest else 0.0

    for tree in forest:
        layout_tree(tree, cur_x)
        cur_x += tree["width"] + gap_x * 1.5

    return {
        "persons": persons,
        "partnerships": partnerships,
        "positions": pos,
        "dimensions": {
            "card_w": card_w,
            "card_h": card_h,
            "gap_x": gap_x,
            "partner_gap": partner_gap,
            "row_h": row_h,
        },
    }
