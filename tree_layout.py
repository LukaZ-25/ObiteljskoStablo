from collections import deque
import re


def extract_year(val):
    """Iz teksta poput '14.05.1952.' ili '1952' izvlači broj godine za sortiranje."""
    if val is None:
        return 9999
    if isinstance(val, int):
        return val
    match = re.search(r"\b(\d{4})\b", str(val))
    return int(match.group(1)) if match else 9999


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
    card_h=74.0,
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
            if p2 not in partner_map[p1]:
                partner_map[p1].append(p2)
            if p1 not in partner_map[p2]:
                partner_map[p2].append(p1)

    placed = set()
    pos = {}

    def get_unit(p, visited_set):
        partners = [
            person_map[pid]
            for pid in partner_map.get(p["id"], [])
            if pid in person_map and pid not in visited_set and pid not in placed
        ]
        # Muško uvijek lijevo, žensko desno
        if p.get("gender") == "F" and any(pt.get("gender") != "F" for pt in partners):
            male = next(pt for pt in partners if pt.get("gender") != "F")
            other_partners = [pt for pt in partners if pt["id"] != male["id"]]
            return [male, p] + other_partners
        return [p] + partners

    def get_ancestors_unit(person, visited):
        """Pronalazi roditelje osobe ako još nisu posjećeni."""
        f_id = person.get("father_id")
        m_id = person.get("mother_id")
        f = person_map.get(f_id) if f_id and f_id not in visited else None
        m = person_map.get(m_id) if m_id and m_id not in visited else None
        if f and m:
            return [f, m]
        if f:
            return [f]
        if m:
            return [m]
        return []

    def get_unit_kids(unit_list, visited_set, exclude_ids=None):
        """Pronalazi svu djecu članova jedinice (opcionalno isključujući već postavljeno dijete)."""
        exclude = exclude_ids or set()
        kids = []
        unit_ids = [u["id"] for u in unit_list]
        for child in persons:
            if child["id"] in visited_set or child["id"] in exclude:
                continue
            f_id = child.get("father_id")
            m_id = child.get("mother_id")
            if f_id in unit_ids or m_id in unit_ids:
                marriage_order = 99
                for idx, uid in enumerate(unit_ids):
                    if uid == m_id or (idx > 0 and uid == f_id):
                        marriage_order = idx
                        break
                kids.append((marriage_order, extract_year(child.get("birth_year")), child))
        kids.sort(key=lambda item: (item[0], item[1]))
        return [item[2] for item in kids]

    def measure_ancestors(anc_unit, focus_child_id, visited):
        """Rekurzivno mjeri širinu grane predaka i njihove ostale djece (siblings)."""
        for u in anc_unit:
            visited.add(u["id"])

        unit_w = len(anc_unit) * card_w + max(0, len(anc_unit) - 1) * partner_gap

        left_anc = None
        right_anc = None
        if len(anc_unit) >= 1:
            p_left = get_ancestors_unit(anc_unit[0], visited)
            if p_left:
                left_anc = measure_ancestors(p_left, anc_unit[0]["id"], visited)
        if len(anc_unit) >= 2:
            p_right = get_ancestors_unit(anc_unit[1], visited)
            if p_right:
                right_anc = measure_ancestors(p_right, anc_unit[1]["id"], visited)

        # Ostala djeca ovih predaka (braća i sestre fokusnog djeteta)
        siblings = get_unit_kids(anc_unit, visited, exclude_ids={focus_child_id})
        sib_trees = []
        sib_total_w = 0.0
        for s in siblings:
            if s["id"] not in visited:
                st = measure_unit(s, visited)
                sib_trees.append(st)
                sib_total_w += st["width"]
        if len(sib_trees) > 1:
            sib_total_w += (len(sib_trees) - 1) * gap_x

        top_w = 0.0
        if left_anc and right_anc:
            top_w = left_anc["width"] + gap_x + right_anc["width"]
        elif left_anc:
            top_w = left_anc["width"]
        elif right_anc:
            top_w = right_anc["width"]

        return {
            "unit": anc_unit,
            "left_anc": left_anc,
            "right_anc": right_anc,
            "sib_trees": sib_trees,
            "sib_total_w": sib_total_w,
            "width": max(unit_w, top_w, sib_total_w),
        }

    def layout_ancestors(anc_tree, anchor_x, side):
        """
        Postavlja pretke i njihovu ostalu djecu (siblings) na pripadajuću stranu:
        - side == 'left': siblings idu lijevo od anchor_x, roditelji centrirani iznad njih i djeteta
        - side == 'right': siblings idu desno od anchor_x, roditelji centrirani iznad djeteta i njih
        """
        unit = anc_tree["unit"]
        unit_w = len(unit) * card_w + max(0, len(unit) - 1) * partner_gap
        sib_trees = anc_tree["sib_trees"]
        sib_total_w = anc_tree["sib_total_w"]

        if side == "left":
            # Siblings idu lijevo od Pradjeda (anchor_x je lijevi rub Pradjeda)
            if sib_trees:
                cur_sx = anchor_x - gap_x - sib_total_w
                for st in sib_trees:
                    layout_tree(st, cur_sx)
                    cur_sx += st["width"] + gap_x
                group_left = anchor_x - gap_x - sib_total_w
                group_right = anchor_x + card_w
            else:
                group_left = anchor_x
                group_right = anchor_x + card_w
        else:
            # Siblings idu desno od Prabake (anchor_x je desni rub Prabake)
            if sib_trees:
                cur_sx = anchor_x + gap_x
                for st in sib_trees:
                    layout_tree(st, cur_sx)
                    cur_sx += st["width"] + gap_x
                group_left = anchor_x - card_w
                group_right = anchor_x + gap_x + sib_total_w
            else:
                group_left = anchor_x - card_w
                group_right = anchor_x

        group_center_x = (group_left + group_right) / 2.0
        cx = group_center_x - unit_w / 2.0
        for u in unit:
            pos[u["id"]] = {"x": cx, "y": u["generation"] * row_h}
            placed.add(u["id"])
            cx += card_w + partner_gap

        left_anc = anc_tree["left_anc"]
        right_anc = anc_tree["right_anc"]
        if left_anc:
            layout_ancestors(left_anc, pos[unit[0]["id"]]["x"], "left")
        if right_anc and len(unit) >= 2:
            layout_ancestors(right_anc, pos[unit[1]["id"]]["x"] + card_w, "right")

    def measure_unit(p, visited):
        unit = [u for u in get_unit(p, visited) if u["id"] not in visited]
        for u in unit:
            visited.add(u["id"])

        unit_w = len(unit) * card_w + max(0, len(unit) - 1) * partner_gap

        # Uzlazni preci za partnere u ovoj jedinici (uključujući njihovu ostalu djecu / siblings)
        partner_ancestors = []
        for idx, u in enumerate(unit):
            p_anc = get_ancestors_unit(u, visited)
            if p_anc:
                partner_ancestors.append((idx, measure_ancestors(p_anc, u["id"], visited)))

        sorted_kids = get_unit_kids(unit, visited)
        kid_trees = []
        kids_total_w = 0.0
        for k in sorted_kids:
            if k["id"] not in visited:
                kt = measure_unit(k, visited)
                kid_trees.append(kt)
                kids_total_w += kt["width"]

        if len(kid_trees) > 1:
            kids_total_w += (len(kid_trees) - 1) * gap_x

        left_extra_w = sum(
            a[1]["sib_total_w"] + gap_x for a in partner_ancestors if a[0] == 0 and a[1]["sib_trees"]
        )
        right_extra_w = sum(
            a[1]["sib_total_w"] + gap_x for a in partner_ancestors if a[0] > 0 and a[1]["sib_trees"]
        )
        own_span_w = unit_w + left_extra_w + right_extra_w

        return {
            "unit": unit,
            "kids": kid_trees,
            "ancestors": partner_ancestors,
            "left_extra_w": left_extra_w,
            "right_extra_w": right_extra_w,
            "width": max(own_span_w, kids_total_w),
        }

    def layout_tree(tree, left_x):
        unit = tree["unit"]
        kids = tree["kids"]
        ancestors = tree["ancestors"]
        unit_w = len(unit) * card_w + max(0, len(unit) - 1) * partner_gap

        if not kids:
            cx = left_x + tree["left_extra_w"] + (
                    tree["width"] - unit_w - tree["left_extra_w"] - tree["right_extra_w"]
            ) / 2.0
            for u in unit:
                pos[u["id"]] = {"x": cx, "y": u["generation"] * row_h}
                placed.add(u["id"])
                cx += card_w + partner_gap
        else:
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

        if ancestors:
            for partner_idx, anc_tree in ancestors:
                partner_id = unit[partner_idx]["id"]
                if partner_idx == 0:
                    layout_ancestors(anc_tree, pos[partner_id]["x"], "left")
                else:
                    layout_ancestors(anc_tree, pos[partner_id]["x"] + card_w, "right")

    roots = sorted(
        [p for p in persons if not p.get("father_id") and not p.get("mother_id")],
        key=lambda x: (x["generation"], extract_year(x.get("birth_year"))),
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

