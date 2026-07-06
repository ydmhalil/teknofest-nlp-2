import datetime
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS structured_campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    raw_page_id INTEGER NOT NULL,
    bank_id TEXT NOT NULL,
    url TEXT NOT NULL,
    title TEXT,
    kampanya_turu TEXT,
    kampanya_baslangic TEXT,
    kampanya_bitis TEXT,
    tarih_sayisi INTEGER,
    facts_json TEXT NOT NULL,
    extracted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_structured_bank ON structured_campaigns(bank_id);
CREATE INDEX IF NOT EXISTS idx_structured_turu ON structured_campaigns(kampanya_turu);
"""


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def clear_structured(conn: sqlite3.Connection):
    conn.execute("DELETE FROM structured_campaigns")
    conn.commit()


def save_structured(conn: sqlite3.Connection, raw_page_id: int, record: dict):
    conn.execute(
        """INSERT INTO structured_campaigns
           (raw_page_id, bank_id, url, title, kampanya_turu, kampanya_baslangic,
            kampanya_bitis, tarih_sayisi, facts_json, extracted_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            raw_page_id,
            record["bank_id"],
            record["url"],
            record["title"],
            record["kampanya_turu"],
            record["kampanya_baslangic"],
            record["kampanya_bitis"],
            record["tarih_sayisi"],
            json.dumps(record["facts"], ensure_ascii=False),
            datetime.datetime.utcnow().isoformat(),
        ),
    )
