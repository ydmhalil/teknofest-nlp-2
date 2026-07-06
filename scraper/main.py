import argparse
import logging
import random
import time

from .config import load_banks
from .discover import discover_bank_urls
from .extract_text import clean_text_from_html, extract_title
from .fetch import Fetcher
from .storage import get_connection, save_page_and_text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

MIN_DELAY_SECONDS = 0.8
MAX_DELAY_SECONDS = 2.0


def run(bank_filter: str | None = None, max_pages: int = 150, limit: int | None = None):
    """
    max_pages: kesif (BFS) asamasinda taranacak sayfa sayisi ustsiniri.
    limit: kesfedilen aday URL'lerden kacinin gercekten cekilip islenecegini
           sinirlar (None = hepsi). Hizli test/smoke-run icin kullanislidir.
    """
    banks = load_banks()
    if bank_filter:
        banks = [b for b in banks if b["id"] == bank_filter]
        if not banks:
            raise SystemExit(f"'{bank_filter}' id'li banka config/banks.yaml icinde bulunamadi")

    conn = get_connection()
    fetcher = Fetcher()
    summary = {}

    try:
        for bank in banks:
            logger.info("== %s icin kesif basliyor (%s) ==", bank["name"], bank["base_url"])
            urls = sorted(discover_bank_urls(bank, fetcher, max_pages=max_pages))
            logger.info("%s: %d aday URL bulundu", bank["id"], len(urls))

            if limit is not None:
                urls = urls[:limit]
                logger.info("%s: --limit nedeniyle %d URL islenecek", bank["id"], len(urls))

            saved = 0
            fetched = 0
            for url in urls:
                html, render_mode_used = fetcher.fetch(url, render_mode=bank.get("render_mode", "auto"))
                fetched += 1
                time.sleep(random.uniform(MIN_DELAY_SECONDS, MAX_DELAY_SECONDS))
                if not html:
                    continue

                text = clean_text_from_html(html, url)
                if len(text) < 100:
                    continue

                title = extract_title(html, url)
                raw_page_id = save_page_and_text(
                    conn, bank["id"], url, render_mode_used, text, title, "trafilatura"
                )
                if raw_page_id:
                    saved += 1

            summary[bank["id"]] = {
                "discovered": len(urls),
                "fetched": fetched,
                "saved_new_or_changed": saved,
            }
            logger.info(
                "%s: %d aday, %d cekildi, %d yeni/degisen kaydedildi",
                bank["id"], len(urls), fetched, saved,
            )
    finally:
        fetcher.close()
        conn.close()

    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Katilim bankalari kampanya veri toplama")
    parser.add_argument("--bank", help="Sadece belirli bir banka id'si icin calistir (orn: albaraka)")
    parser.add_argument("--max-pages", type=int, default=150, help="Kesif (BFS) sayfa ustsiniri")
    parser.add_argument("--limit", type=int, default=None, help="Islenecek aday URL sayisini sinirla (test icin)")
    args = parser.parse_args()

    result = run(bank_filter=args.bank, max_pages=args.max_pages, limit=args.limit)
    print(result)
