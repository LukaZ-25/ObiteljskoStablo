import os
import sys
import socket
import threading
import webbrowser
from database import (
    init_db,
    fetch_all_persons,
    fetch_person_children,
    fetch_raw_tree,
    replace_tree,
    create_backup,
)
from flask import Flask, request, jsonify, render_template
from tree_layout import compute_tree_layout
from flask import Response
from pdf_export import generate_tree_pdf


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
DB_PATH = os.path.join(EXE_DIR, "obitelj.db")
BACKUP_DIR = os.path.join(EXE_DIR, "backups")


@app.route("/")
def index():
    return render_template("index.html")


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
                "first name": p["first_name"] or "",
                "last name": p["last_name"] or "",
                "gender": p["gender"] or "M",
                "birth year": p["birth_year"] or "",
                "death year": p["death_year"] or ""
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
    tree_data = request.get_json()
    if not isinstance(tree_data, list):
        return jsonify({"error": "Očekivana je lista osoba"}), 400

    synced_count = replace_tree(DB_PATH, tree_data)
    return jsonify({"synced": synced_count}), 200


@app.route("/api/full-tree", methods=["GET"])
def get_full_tree():
    persons, partnerships = fetch_raw_tree(DB_PATH)
    return jsonify(compute_tree_layout(persons, partnerships))


@app.route("/api/export/pdf", methods=["GET"])
def export_pdf():
    # Pozivamo već postojeću get_full_tree() logiku da dobijemo osobe i partnerstva
    tree_data = get_full_tree().get_json()
    pdf_bytes = generate_tree_pdf(tree_data)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=ObiteljskoStablo.pdf"},
    )


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


if __name__ == "__main__":
    init_db(DB_PATH)
    create_backup(DB_PATH, BACKUP_DIR)
    port = find_free_port()
    url = f"http://127.0.0.1:{port}"
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False)
