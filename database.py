import sqlite3
import os
import glob
from datetime import datetime


def get_db(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def migrate_schema(conn):
    """Sigurno dodaje nove stupce u postojeću bazu bez brisanja podataka."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(persons)").fetchall()}
    if "maiden_name" not in cols:
        conn.execute("ALTER TABLE persons ADD COLUMN maiden_name TEXT;")
    if "notes" not in cols:
        conn.execute("ALTER TABLE persons ADD COLUMN notes TEXT;")


def init_db(db_path):
    with get_db(db_path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS persons (
                id TEXT PRIMARY KEY,
                first_name TEXT NOT NULL,
                last_name TEXT,
                maiden_name TEXT,
                gender TEXT CHECK(gender IN ('M', 'F')),
                birth_year TEXT,
                death_year TEXT,
                notes TEXT,
                father_id TEXT REFERENCES persons(id) ON DELETE SET NULL,
                mother_id TEXT REFERENCES persons(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS partnerships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person1_id TEXT NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
                person2_id TEXT NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
                note TEXT
            );
        """)
        migrate_schema(conn)


def fetch_all_persons(db_path):
    with get_db(db_path) as conn:
        rows = conn.execute("SELECT * FROM persons").fetchall()
        return [dict(r) for r in rows]


def fetch_person_children(db_path, person_id):
    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM persons WHERE father_id = ? OR mother_id = ?",
            (str(person_id), str(person_id)),
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_raw_tree(db_path):
    with get_db(db_path) as conn:
        persons = [dict(r) for r in conn.execute("SELECT * FROM persons").fetchall()]
        partnerships = [dict(r) for r in conn.execute("SELECT * FROM partnerships").fetchall()]

    for p in persons:
        p["id"] = str(p["id"])
        p["father_id"] = str(p["father_id"]) if p["father_id"] is not None else None
        p["mother_id"] = str(p["mother_id"]) if p["mother_id"] is not None else None

    for pt in partnerships:
        pt["person1_id"] = str(pt["person1_id"])
        pt["person2_id"] = str(pt["person2_id"])

    return persons, partnerships


def replace_tree(db_path, tree_data):
    with get_db(db_path) as conn:
        migrate_schema(conn)
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute("DELETE FROM partnerships;")
        conn.execute("DELETE FROM persons;")

        genders = {
            str(node["id"]): node.get("data", {}).get("gender", "M")
            for node in tree_data
        }

        for node in tree_data:
            pid = str(node["id"])
            data = node.get("data", {})
            parents = node.get("rels", {}).get("parents", [])

            father_id = None
            mother_id = None
            for par_id in parents:
                par_id_str = str(par_id)
                if genders.get(par_id_str) == "F":
                    mother_id = par_id_str
                else:
                    father_id = par_id_str

            birth_year = str(data.get("birth year")).strip() if data.get("birth year") else None
            death_year = str(data.get("death year")).strip() if data.get("death year") else None
            maiden_name = str(data.get("maiden name")).strip() if data.get("maiden name") else None
            notes = str(data.get("notes")).strip() if data.get("notes") else None

            conn.execute(
                """
                INSERT INTO persons (
                    id, first_name, last_name, maiden_name, gender,
                    birth_year, death_year, notes, father_id, mother_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    data.get("first name") or "Nepoznato",
                    data.get("last name") or "",
                    maiden_name,
                    genders[pid],
                    birth_year,
                    death_year,
                    notes,
                    father_id,
                    mother_id,
                ),
            )

        seen_pairs = set()
        for node in tree_data:
            p1 = str(node["id"])
            for spouse in node.get("rels", {}).get("spouses", []):
                p2 = str(spouse)
                pair = tuple(sorted([p1, p2]))
                if pair not in seen_pairs and p2 in genders:
                    seen_pairs.add(pair)
                    conn.execute(
                        "INSERT INTO partnerships (person1_id, person2_id) VALUES (?, ?)",
                        (pair[0], pair[1]),
                    )

        conn.execute("PRAGMA foreign_keys = ON;")

    return len(tree_data)


def create_backup(db_path, backup_dir, keep_last=15):
    if not os.path.exists(db_path):
        return None

    with get_db(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
        if count == 0:
            return None

    os.makedirs(backup_dir, exist_ok=True)
    db_stem = os.path.splitext(os.path.basename(db_path))[0]
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_path = os.path.join(backup_dir, f"{db_stem}_{timestamp}.db")

    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(backup_path)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()

    # Zadržavamo samo zadnjih `keep_last` sigurnosnih kopija za tu bazu
    existing = sorted(glob.glob(os.path.join(backup_dir, f"{db_stem}_*.db")))
    if len(existing) > keep_last:
        for old_file in existing[:-keep_last]:
            os.remove(old_file)

    return backup_path


def count_persons(db_path):
    with get_db(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]


def validate_and_import_db(source_path, target_db_path, backup_dir):
    # 1. Provjera je li datoteka valjana SQLite baza i ima li tražene tablice
    try:
        conn = sqlite3.connect(source_path)
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "persons" not in tables or "partnerships" not in tables:
            conn.close()
            return False, "Odabrana datoteka ne sadrži tablice 'persons' i 'partnerships'."

        count = conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
        conn.close()
    except sqlite3.Error:
        return False, "Odabrana datoteka nije ispravna SQLite baza podataka."

    # 2. Sigurnosni backup trenutne baze prije zamjene
    create_backup(target_db_path, backup_dir)

    # 3. Sigurno kopiranje nove baze preko postojeće (uz obavezno zatvaranje konekcija na Windowsu)
    src = sqlite3.connect(source_path)
    dst = sqlite3.connect(target_db_path)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()

    # 4. Automatska migracija ako je uvezena starija verzija baze (dodaje maiden_name i notes)
    init_db(target_db_path)

    return True, count


def create_db_snapshot(db_path, dest_path):
    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(dest_path)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
