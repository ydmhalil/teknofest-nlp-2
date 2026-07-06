import datetime
import hashlib
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bank_id TEXT NOT NULL,
    url TEXT NOT NULL,
    render_mode TEXT,
    content_hash TEXT,
    fetched_at TEXT NOT NULL,
    is_latest INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS extracted_texts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    raw_page_id INTEGER NOT NULL,
    title TEXT,
    clean_text TEXT NOT NULL,
    extraction_method TEXT,
    FOREIGN KEY (raw_page_id) REFERENCES raw_pages (id)
);

CREATE INDEX IF NOT EXISTS idx_raw_pages_url ON raw_pages(url);
CREATE INDEX IF NOT EXISTS idx_raw_pages_bank ON raw_pages(bank_id);
"""


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def latest_hash_for_url(conn: sqlite3.Connection, url: str):
    row = conn.execute(
        "SELECT content_hash FROM raw_pages WHERE url = ? AND is_latest = 1 "
        "ORDER BY id DESC LIMIT 1",
        (url,),
    ).fetchone()
    return row[0] if row else None


def save_page_and_text(
    conn: sqlite3.Connection,
    bank_id: str,
    url: str,
    render_mode: str,
    clean_text: str,
    title: str,
    extraction_method: str,
):
    """Icerik degismemisse hicbir sey yazmaz (None doner). Degismisse/yeniyse yeni
    versiyon olarak kaydeder ve eski kaydi is_latest=0 yapar (gecmis silinmez)."""
    new_hash = content_hash(clean_text)
    old_hash = latest_hash_for_url(conn, url)
    if old_hash == new_hash:
        return None

    conn.execute("UPDATE raw_pages SET is_latest = 0 WHERE url = ?", (url,))
    cur = conn.execute(
        "INSERT INTO raw_pages (bank_id, url, render_mode, content_hash, fetched_at, is_latest) "
        "VALUES (?, ?, ?, ?, ?, 1)",
        (bank_id, url, render_mode, new_hash, datetime.datetime.utcnow().isoformat()),
    )
    raw_page_id = cur.lastrowid
    conn.execute(
        "INSERT INTO extracted_texts (raw_page_id, title, clean_text, extraction_method) "
        "VALUES (?, ?, ?, ?)",
        (raw_page_id, title, clean_text, extraction_method),
    )
    conn.commit()
    return raw_page_id


def get_unique_campaign_texts(conn: sqlite3.Connection, bank_id: str | None = None):
    """Ayni icerigin (ayni bankanin farkli aynali domainlerinden gelen) tekrar
    tekrar islenmesini/raporlanmasini onlemek icin content_hash bazinda
    tekillestirilmis kayitlari dondurur. Her hash icin en eski URL kanonik kabul edilir."""
    query = """
        SELECT rp.bank_id, rp.content_hash, MIN(rp.url) AS canonical_url,
               COUNT(*) AS mirror_count, et.title, et.clean_text
        FROM raw_pages rp
        JOIN extracted_texts et ON et.raw_page_id = rp.id
        WHERE rp.is_latest = 1
    """
    params = ()
    if bank_id:
        query += " AND rp.bank_id = ?"
        params = (bank_id,)
    query += " GROUP BY rp.bank_id, rp.content_hash"

    return conn.execute(query, params).fetchall()
