import sqlite3
from pathlib import Path

from .extract import extract_record
from .storage import clear_structured, get_connection, save_structured

RAW_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"


def run():
    conn = get_connection()
    clear_structured(conn)

    rows = conn.execute(
        """SELECT rp.id, rp.bank_id, rp.url, et.title, et.clean_text
           FROM raw_pages rp JOIN extracted_texts et ON et.raw_page_id = rp.id
           WHERE rp.is_latest = 1"""
    ).fetchall()

    for raw_page_id, bank_id, url, title, text in rows:
        record = extract_record(bank_id, url, title, text)
        save_structured(conn, raw_page_id, record)

    conn.commit()

    summary = conn.execute(
        "SELECT kampanya_turu, COUNT(*) FROM structured_campaigns GROUP BY kampanya_turu ORDER BY COUNT(*) DESC"
    ).fetchall()
    conn.close()
    return len(rows), summary


if __name__ == "__main__":
    total, summary = run()
    print(f"Islenen kayit: {total}")
    for turu, adet in summary:
        print(f"  {turu}: {adet}")
