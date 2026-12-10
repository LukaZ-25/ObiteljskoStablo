import io
import os
import sys
import socket
import threading
import webbrowser
import logging
import tempfile
import configparser
from database import (
    init_db,
    fetch_all_persons,
    fetch_person_children,
    fetch_raw_tree,
    replace_tree,
    create_backup,
    count_persons,
    validate_and_import_db,
    create_db_snapshot,
)
from flask import Flask, request, jsonify, render_template, Response, send_file
from tree_layout import compute_tree_layout
from pdf_export import generate_tree_pdf
from datetime import datetime


if getattr(sys, "frozen", False):
    # Kada radi kao zapakirani .exe (PyInstaller)
    EXE_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, "_MEIPASS", EXE_DIR)
else:
    # Kada radi kao obična Python skripta
    EXE_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = EXE_DIR

app = Flask(
    __name__,
    template_folder=os.path.join(BUNDLE_DIR, "templates"),
    static_folder=os.path.join(BUNDLE_DIR, "static"),
)

SETTINGS_PATH = os.path.join(EXE_DIR, "settings.ini")
BACKUP_DIR = os.path.join(EXE_DIR, "backups")


def load_active_db_name():
    config = configparser.ConfigParser()
    if os.path.exists(SETTINGS_PATH):
        config.read(SETTINGS_PATH, encoding="utf-8")
        db_name = config.get("Database", "active_db", fallback="obitelj.db").strip()
        if db_name:
            return os.path.basename(db_name)
    save_active_db_name("obitelj.db")
    return "obitelj.db"


def save_active_db_name(db_name):
    clean_name = os.path.basename(db_name.strip())
    if not clean_name.endswith(".db"):
        clean_name += ".db"
    config = configparser.ConfigParser()
    config["Database"] = {"active_db": clean_name}
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        config.write(f)
    return clean_name


ACTIVE_DB_NAME = load_active_db_name()
DB_PATH = os.path.join(EXE_DIR, ACTIVE_DB_NAME)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(os.path.join(EXE_DIR, "app.log"), mode="w", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


@app.route("/")
def index():
    return render_template("index.html", active_db=ACTIVE_DB_NAME)


@app.route("/api/persons", methods=["GET"])
def get_persons():
    return jsonify(fetch_all_persons(DB_PATH))


@app.route("/api/person/<int:person_id>/children", methods=["GET"])
def get_person_children(person_id):
    return jsonify(fetch_person_children(DB_PATH, person_id))


@app.route("/api/tree", methods=["GET"])
def get_tree():
    persons, partnerships = fetch_raw_tree(DB_PATH)

    nodes = {}
    for p in persons:
        pid = str(p["id"])
        parents = []
        if p["father_id"]:
            parents.append(str(p["father_id"]))
        if p["mother_id"]:
            parents.append(str(p["mother_id"]))

        nodes[pid] = {
            "id": pid,
            "data": {
                "first name": p.get("first_name") or "",
                "last name": p.get("last_name") or "",
                "maiden name": p.get("maiden_name") or "",
                "gender": p.get("gender") or "M",
                "birth year": p.get("birth_year") if p.get("birth_year") is not None else "",
                "death year": p.get("death_year") if p.get("death_year") is not None else "",
                "notes": p.get("notes") or ""
            },
            "rels": {
                "parents": parents,
                "spouses": [],
                "children": []
            }
        }

    for pid, node in nodes.items():
        for parent_id in node["rels"]["parents"]:
            if parent_id in nodes:
                nodes[parent_id]["rels"]["children"].append(pid)

    for part in partnerships:
        p1 = str(part["person1_id"])
        p2 = str(part["person2_id"])
        if p1 in nodes and p2 in nodes:
            if p2 not in nodes[p1]["rels"]["spouses"]:
                nodes[p1]["rels"]["spouses"].append(p2)
            if p1 not in nodes[p2]["rels"]["spouses"]:
                nodes[p2]["rels"]["spouses"].append(p1)

    return jsonify(list(nodes.values()))


@app.route("/api/tree/sync", methods=["POST"])
def sync_tree():
    tree_data = request.get_json(silent=True)
    if not isinstance(tree_data, list):
        logger.warning("Odbijen sync: podaci nisu lista.")
        return jsonify({"error": "Očekivana je lista osoba"}), 400

    # Zaštita: ne dopuštamo brisanje postojeće baze praznim nizom
    if len(tree_data) == 0 and count_persons(DB_PATH) > 0:
        logger.warning("Odbijen sync: pokušaj prepisivanja postojeće baze praznom listom.")
        return jsonify({"error": "Odbijeno: nije dopušteno prebrisati postojeću bazu praznim stablom."}), 400

    # Provjera strukture svake osobe prije diranja baze
    for idx, node in enumerate(tree_data):
        if not isinstance(node, dict) or not node.get("id") or not isinstance(node.get("data"), dict):
            logger.warning(f"Odbijen sync: neispravan zapis na poziciji {idx}.")
            return jsonify({"error": f"Neispravan zapis osobe na poziciji {idx}"}), 400

    try:
        synced_count = replace_tree(DB_PATH, tree_data)
        logger.info(f"Stablo uspješno sinkronizirano ({synced_count} osoba).")
        return jsonify({"synced": synced_count}), 200
    except Exception as e:
        logger.exception("Greška pri spremanju stabla u bazu:")
        return jsonify({"error": str(e)}), 500


@app.route("/api/full-tree", methods=["GET"])
def get_full_tree():
    persons, partnerships = fetch_raw_tree(DB_PATH)
    return jsonify(compute_tree_layout(persons, partnerships))


@app.route("/api/export/pdf", methods=["GET"])
def export_pdf():
    # Pozivamo već postojeću get_full_tree() logiku da dobijemo osobe i partnerstva
    tree_data = get_full_tree().get_json()
    pdf_bytes = generate_tree_pdf(tree_data)
    db_stem = os.path.splitext(ACTIVE_DB_NAME)[0]
    filename = f"{db_stem}_stablo.pdf"

    return send_file(
        io.BytesIO(pdf_bytes),
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf",
    )


@app.route("/api/export/db", methods=["GET"])
def export_db():
    if not os.path.exists(DB_PATH):
        return jsonify({"error": "Baza podataka još ne postoji."}), 404

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    tmp.close()
    create_db_snapshot(DB_PATH, tmp.name)

    db_stem = os.path.splitext(ACTIVE_DB_NAME)[0]
    filename = f"{db_stem}_backup_{datetime.now().strftime('%Y-%m-%d')}.db"
    logger.info(f"Ručni export baze: {filename}")
    return send_file(
        tmp.name,
        as_attachment=True,
        download_name=filename,
        mimetype="application/octet-stream",
    )


@app.route("/api/active-db", methods=["GET"])
def get_active_db():
    return jsonify({"active_db": ACTIVE_DB_NAME}), 200


@app.route("/api/import/db", methods=["POST"])
def import_db():
    global ACTIVE_DB_NAME, DB_PATH

    if "file" not in request.files:
        return jsonify({"error": "Nije odabrana datoteka."}), 400

    uploaded = request.files["file"]
    if not uploaded.filename:
        return jsonify({"error": "Prazan naziv datoteke."}), 400

    target_name = os.path.basename(uploaded.filename.strip())
    if not target_name.lower().endswith((".db", ".sqlite", ".sqlite3")):
        target_name += ".db"
    target_path = os.path.join(EXE_DIR, target_name)

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    tmp.close()
    try:
        uploaded.save(tmp.name)
        ok, result = validate_and_import_db(tmp.name, target_path, BACKUP_DIR)
        if not ok:
            logger.warning(f"Neuspješan import baze '{target_name}': {result}")
            return jsonify({"error": result}), 400

        ACTIVE_DB_NAME = save_active_db_name(target_name)
        DB_PATH = os.path.join(EXE_DIR, ACTIVE_DB_NAME)
        logger.info(f"Aktivna baza prebačena na '{ACTIVE_DB_NAME}' ({result} osoba).")
        return jsonify({"imported": result, "active_db": ACTIVE_DB_NAME}), 200
    finally:
        if os.path.exists(tmp.name):
            os.remove(tmp.name)


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


if __name__ == "__main__":
    init_db(DB_PATH)
    backup_file = create_backup(DB_PATH, BACKUP_DIR)
    if backup_file:
        logger.info(f"Kreiran automatski backup: {os.path.basename(backup_file)}")
    port = find_free_port()
    url = f"http://127.0.0.1:{port}"
    logger.info(f"Pokretanje aplikacije na {url}")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False)
