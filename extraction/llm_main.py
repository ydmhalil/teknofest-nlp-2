import logging
import sqlite3
import time
from pathlib import Path

from .llm_extract import extract_vade_indirim_with_llm, extract_with_llm
from .llm_storage import already_processed, get_connection, save_llm_result

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

RAW_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"


def run(bank_filter: str | None = None):
    conn = get_connection()
    raw_conn = sqlite3.connect(RAW_DB_PATH)

    q = (
        "SELECT rp.id, rp.bank_id, et.clean_text FROM raw_pages rp "
        "JOIN extracted_texts et ON et.raw_page_id = rp.id WHERE rp.is_latest = 1"
    )
    params = ()
    if bank_filter:
        q += " AND rp.bank_id = ?"
        params = (bank_filter,)

    rows = raw_conn.execute(q, params).fetchall()
    logger.info("Toplam %d kayit, LLM zenginlestirmesi basliyor (zaten islenenler atlanacak)", len(rows))

    done, skipped, failed = 0, 0, 0
    t_start = time.time()
    for i, (raw_page_id, bank_id, text) in enumerate(rows, 1):
        if already_processed(conn, raw_page_id):
            skipped += 1
            continue

        result = extract_with_llm(text)
        if result is None:
            failed += 1
            continue

        # Vade/indirim, kar payi/hedef kitle/ozetten AYRI, odakli bir cagriyla
        # cikarilir (tek cagriya cok gorev eklemek dogrulugu dusuruyordu -
        # bkz. llm_extract.py). Bu cagri basarisiz olsa bile ana sonuc
        # (kar payi, hedef kitle, ozet) kaybolmasin diye kayit yine kaydedilir.
        vade_indirim = extract_vade_indirim_with_llm(text) or {}
        result.update(vade_indirim)

        save_llm_result(conn, raw_page_id, result)
        done += 1

        if done % 25 == 0:
            elapsed = time.time() - t_start
            logger.info(
                "%d/%d islendi (atlanan=%d, basarisiz=%d) — %.1f sn/kayit ortalama",
                i, len(rows), skipped, failed, elapsed / done,
            )

    logger.info("BITTI: islenen=%d, atlanan=%d, basarisiz=%d", done, skipped, failed)
    conn.close()
    raw_conn.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--bank", default=None)
    args = parser.parse_args()
    run(bank_filter=args.bank)
