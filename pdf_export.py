import os
import sys
from fpdf import FPDF
from tree_layout import compute_tree_layout


if getattr(sys, "frozen", False):
    BUNDLE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    BUNDLE_DIR = os.path.dirname(os.path.abspath(__file__))

FONT_REGULAR = os.path.join(BUNDLE_DIR, "static", "vendor", "dejavu-fonts", "DejaVuSans.ttf")
FONT_BOLD = os.path.join(BUNDLE_DIR, "static", "vendor", "dejavu-fonts", "DejaVuSans-Bold.ttf")


def generate_tree_pdf(tree_data):
    """Prima dict {'persons': [...], 'partnerships': [...]} i vraća bajtove vektorskog PDF-a."""
    persons = tree_data.get("persons", [])
    partnerships = tree_data.get("partnerships", [])

    # normalizacija ID-jeva
    for p in persons:
        p["id"] = str(p["id"])
        if p.get("father_id") is not None:
            p["father_id"] = str(p["father_id"])
        if p.get("mother_id") is not None:
            p["mother_id"] = str(p["mother_id"])
    for pt in partnerships:
        pt["person1_id"] = str(pt["person1_id"])
        pt["person2_id"] = str(pt["person2_id"])

    # Dimenzije u milimetrima (mm) za vektorski PDF
    card_w = 46.0
    card_h = 21.0
    gap_x = 10.0
    partner_gap = 4.5
    row_h = 42.0
    margin = 20.0

    if not persons:
        pdf = FPDF(unit="mm", format="A4")
        pdf.add_page()
        pdf.add_font("DejaVu", "", FONT_REGULAR)
        pdf.set_font("DejaVu", size=14)
        pdf.cell(0, 10, "Obiteljsko stablo je trenutno prazno.")
        return bytes(pdf.output())

    layout = compute_tree_layout(
        persons,
        partnerships,
        card_w=card_w,
        card_h=card_h,
        gap_x=gap_x,
        partner_gap=partner_gap,
        row_h=row_h,
        center_forest=False,
    )
    pos = layout["positions"]

    # Izračun točnih granica cijelog stabla za jednu veliku stranicu
    min_x = min(v["x"] for v in pos.values())
    max_x = max(v["x"] + card_w for v in pos.values())
    min_y = min(v["y"] for v in pos.values())
    max_y = max(v["y"] + card_h for v in pos.values())

    header_h = 16.0
    page_w = max(210.0, (max_x - min_x) + margin * 2)
    page_h = max(148.0, (max_y - min_y) + margin * 2 + header_h)

    offset_x = margin - min_x
    offset_y = margin + header_h - min_y

    pdf = FPDF(unit="mm", format=(page_w, page_h))
    pdf.set_auto_page_break(False)
    pdf.add_page()

    pdf.add_font("DejaVu", "", FONT_REGULAR)
    pdf.add_font("DejaVu", "B", FONT_BOLD)

    # Naslov na vrhu dokumenta
    pdf.set_font("DejaVu", "B", 16)
    pdf.set_text_color(30, 41, 59)
    pdf.set_xy(margin, margin - 6)
    pdf.cell(0, 10, f"Obiteljsko stablo (ukupno osoba: {len(persons)})")

    # 1. Linije partnerstva (narančasta)
    pdf.set_draw_color(217, 119, 6)
    pdf.set_line_width(0.6)
    for pt in partnerships:
        a = pos.get(pt["person1_id"])
        b = pos.get(pt["person2_id"])
        if a and b:
            pdf.line(
                a["x"] + offset_x + card_w / 2.0,
                a["y"] + offset_y + card_h / 2.0,
                b["x"] + offset_x + card_w / 2.0,
                b["y"] + offset_y + card_h / 2.0,
            )

    # 2. Linije roditelj -> dijete (siva, bez preklapanja)
    obitelji = {}
    for child in persons:
        if not child.get("father_id") and not child.get("mother_id"):
            continue
        kljuc = f"{child.get('father_id') or 'none'}_{child.get('mother_id') or 'none'}"
        if kljuc not in obitelji:
            obitelji[kljuc] = {
                "father_id": child.get("father_id"),
                "mother_id": child.get("mother_id"),
                "children": [],
            }
        obitelji[kljuc]["children"].append(child)

    pdf.set_draw_color(100, 116, 139)
    pdf.set_line_width(0.4)
    for idx, ob in enumerate(obitelji.values()):
        f_pos = pos.get(ob["father_id"]) if ob["father_id"] else None
        m_pos = pos.get(ob["mother_id"]) if ob["mother_id"] else None
        if not f_pos and not m_pos:
            continue

        if f_pos and m_pos:
            start_x = (f_pos["x"] + m_pos["x"] + card_w) / 2.0 + offset_x
            start_y = f_pos["y"] + card_h / 2.0 + offset_y
        else:
            single = f_pos or m_pos
            start_x = single["x"] + card_w / 2.0 + offset_x
            start_y = single["y"] + card_h + offset_y

        pomak = 6.0 + (idx % 6) * 2.2
        grananje_y = (f_pos or m_pos)["y"] + card_h + offset_y + pomak

        pdf.line(start_x, start_y, start_x, grananje_y)

        sve_x = [start_x]
        for c in ob["children"]:
            if c["id"] in pos:
                sve_x.append(pos[c["id"]]["x"] + card_w / 2.0 + offset_x)
        pdf.line(min(sve_x), grananje_y, max(sve_x), grananje_y)

        for c in ob["children"]:
            c_pos = pos.get(c["id"])
            if c_pos:
                end_x = c_pos["x"] + card_w / 2.0 + offset_x
                pdf.line(end_x, grananje_y, end_x, c_pos["y"] + offset_y)

    # 3. Kartice osoba
    for p in persons:
        p_pos = pos[p["id"]]
        x = p_pos["x"] + offset_x
        y = p_pos["y"] + offset_y
        is_female = p.get("gender") == "F"

        if is_female:
            pdf.set_fill_color(253, 242, 248)
            pdf.set_draw_color(219, 39, 119)
        else:
            pdf.set_fill_color(239, 246, 255)
            pdf.set_draw_color(37, 99, 235)

        pdf.set_line_width(0.45)
        pdf.rect(x, y, card_w, card_h, style="DF")

        # Ime i prezime
        puno_ime = f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()
        maiden = p.get("maiden_name")
        pdf.set_font("DejaVu", "B", 8.0)
        pdf.set_text_color(15, 23, 42)
        pdf.set_xy(x + 1, y + (2.2 if maiden else 3.5))
        pdf.cell(card_w - 2, 4.5, puno_ime, align="C")

        # Djevojačko prezime (ako postoji)
        if maiden:
            pdf.set_font("DejaVu", "", 7.0)
            pdf.set_text_color(157, 23, 77)
            pdf.set_xy(x + 1, y + 7.2)
            pdf.cell(card_w - 2, 4.0, f"(rođ. {maiden})", align="C")

        # Godine rođenja i smrti
        b_year = p.get("birth_year")
        d_year = p.get("death_year")
        if b_year or d_year:
            godine = f"{b_year or '?'} – {d_year or ''}"
            pdf.set_font("DejaVu", "", 7.0)
            pdf.set_text_color(71, 85, 105)
            pdf.set_xy(x + 1, y + (12.5 if maiden else 10.5))
            pdf.cell(card_w - 2, 4.2, godine, align="C")


    return bytes(pdf.output())
