import datetime
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS llm_enrichment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    raw_page_id INTEGER NOT NULL UNIQUE,
    dolayli_kar_payi_var_mi INTEGER,
    dolayli_kar_payi_ifade TEXT,
    hedef_kitle_json TEXT,
    kampanya_ozeti TEXT,
    processed_at TEXT NOT NULL
);
"""

# Sonradan eklenen sutunlar (eski veritabanlarinda olmayabilir) - additive migration
_MIGRATIONS = [
    ("kar_payi_sayisal_var_mi", "INTEGER"),
    ("kar_payi_sayisal_deger", "REAL"),
    ("vade_sayisal_var_mi", "INTEGER"),
    ("vade_sayisal_ay", "REAL"),
    ("indirim_sayisal_var_mi", "INTEGER"),
    ("indirim_sayisal_deger", "REAL"),
]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(llm_enrichment)").fetchall()}
    for col_name, col_type in _MIGRATIONS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE llm_enrichment ADD COLUMN {col_name} {col_type}")
    conn.commit()
    return conn


def already_processed(conn: sqlite3.Connection, raw_page_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM llm_enrichment WHERE raw_page_id = ?", (raw_page_id,)
    ).fetchone()
    return row is not None


def save_llm_result(conn: sqlite3.Connection, raw_page_id: int, result: dict):
    kar = result.get("dolayli_kar_payi_ifadesi", {}) or {}
    kar_sayisal = result.get("kar_payi_sayisal", {}) or {}
    vade_sayisal = result.get("vade_sayisal", {}) or {}
    indirim_sayisal = result.get("indirim_sayisal", {}) or {}
    conn.execute(
        """INSERT OR REPLACE INTO llm_enrichment
           (raw_page_id, dolayli_kar_payi_var_mi, dolayli_kar_payi_ifade,
            kar_payi_sayisal_var_mi, kar_payi_sayisal_deger,
            vade_sayisal_var_mi, vade_sayisal_ay,
            indirim_sayisal_var_mi, indirim_sayisal_deger,
            hedef_kitle_json, kampanya_ozeti, processed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            raw_page_id,
            1 if kar.get("var_mi") else 0,
            kar.get("ifade", ""),
            1 if kar_sayisal.get("var_mi") else 0,
            kar_sayisal.get("deger", 0) or 0,
            1 if vade_sayisal.get("var_mi") else 0,
            vade_sayisal.get("ay", 0) or 0,
            1 if indirim_sayisal.get("var_mi") else 0,
            indirim_sayisal.get("deger", 0) or 0,
            json.dumps(result.get("hedef_kitle", []), ensure_ascii=False),
            result.get("kampanya_ozeti", ""),
            datetime.datetime.utcnow().isoformat(),
        ),
    )
    conn.commit()
