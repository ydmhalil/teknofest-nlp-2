import logging
import re
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup

from .fetch import Fetcher

logger = logging.getLogger(__name__)

KEYWORD = re.compile(r"kampanya", re.IGNORECASE)


def _same_domain(url: str, base_url: str) -> bool:
    return urlparse(url).netloc == urlparse(base_url).netloc


def _extract_links(html: str, page_url: str):
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        full = urljoin(page_url, href).split("#")[0]
        text = a.get_text(" ", strip=True)
        links.append((full, text))
    return links


def _is_relevant(url: str, anchor_text: str) -> bool:
    path = urlparse(url).path
    return bool(KEYWORD.search(path) or KEYWORD.search(anchor_text or ""))


def sitemap_urls(base_url: str, fetcher: Fetcher, max_nested: int = 5):
    """sitemap.xml / sitemap_index.xml uzerinden 'kampanya' iceren URL'leri toplar."""
    found = set()
    candidates = [urljoin(base_url, "/sitemap.xml"), urljoin(base_url, "/sitemap_index.xml")]
    seen = set()

    while candidates and max_nested > 0:
        sm_url = candidates.pop(0)
        if sm_url in seen:
            continue
        seen.add(sm_url)
        max_nested -= 1
        try:
            r = fetcher.session.get(sm_url, timeout=10)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
        except Exception:
            continue

        for elem in root.iter():
            if elem.tag.endswith("loc") and elem.text:
                loc = elem.text.strip()
                if loc.endswith(".xml") and KEYWORD.search(loc):
                    candidates.append(loc)
                elif KEYWORD.search(urlparse(loc).path):
                    found.add(loc)

    return found


MIN_LINKS_BEFORE_JS_RETRY = 3


def bfs_discover(
    base_url: str,
    seed_paths,
    fetcher: Fetcher,
    max_depth: int = 2,
    max_pages: int = 150,
    use_js_fallback: bool = True,
):
    """Ayni domain icinde 'kampanya' gecen linkleri sinirli derinlikte BFS ile kesfeder.

    depth 0 (tohum sayfalar) icin: alakasiz linkler de bir seviye daha takip edilir,
    boylece menude "Avantajlar" gibi kampanya kelimesi gecmeyen bir baslik altinda
    saklanan kampanya sayfalarina da ulasilabilir. depth >= 1 icin sadece alakali
    linkler bir sonraki seviyeye tasinir (kontrolsuz buyumeyi onlemek icin).

    use_js_fallback=True ise: statik HTML'de ayni-domain link sayisi cok azsa
    (Nuxt/React/Vue gibi tamamen client-side render edilen siteler, statik
    HTML'de menu/link barındırmaz) sayfa Playwright ile de acilip linkler
    oradan da cikarilir. Boylece 'render_mode: static' olarak bilinen
    bankalarda gereksiz yavaslatma yapmadan, SPA olan sitelerde de kesif
    calisabilir hale gelir.
    """
    seed_urls = {urljoin(base_url, p) for p in seed_paths}
    to_visit = [(u, 0) for u in seed_urls]
    visited = set()
    relevant = set()
    fetched_count = 0

    while to_visit and fetched_count < max_pages:
        url, depth = to_visit.pop(0)
        if url in visited or depth > max_depth:
            continue
        visited.add(url)

        html = fetcher.fetch_static(url)
        fetched_count += 1

        links = _extract_links(html, url) if html else []
        same_domain_links = [l for l in links if _same_domain(l[0], base_url)]
        relevant_links = [l for l in links if _same_domain(l[0], base_url) and _is_relevant(*l)]

        needs_js_retry = use_js_fallback and (
            len(same_domain_links) < MIN_LINKS_BEFORE_JS_RETRY
            # Hala derinlesebilecegimiz (depth < max_depth) bir sayfa statik
            # olarak hic alt-kampanya linki vermiyorsa suphelidir: kart/liste
            # widget'lari cogu zaman JS ile sonradan yukleniyor (orn. Ziraat
            # Katilim'in /kampanyalar/<kategori> sayfalari tohum degil, depth=1
            # kategori sayfalari; sadece 'url in seed_urls' kontrolu bunlari
            # kacırıyordu).
            or (depth < max_depth and len(relevant_links) == 0)
        )
        if needs_js_retry:
            js_html = fetcher.fetch_with_playwright(url)
            if js_html:
                js_links = _extract_links(js_html, url)
                if len(js_links) > len(links):
                    links = js_links
                    logger.info("SPA/JS-render fallback ile link bulundu: %s", url)

        for link, text in links:
            if not _same_domain(link, base_url) or link in visited:
                continue
            if _is_relevant(link, text):
                relevant.add(link)
                if depth + 1 <= max_depth:
                    to_visit.append((link, depth + 1))
            elif depth == 0:
                to_visit.append((link, depth + 1))

    return relevant


def discover_bank_urls(bank_cfg: dict, fetcher: Fetcher, max_pages: int = 150):
    base_url = bank_cfg["base_url"]
    seed_paths = bank_cfg.get("kampanya_listing_paths", ["/"])
    use_js_fallback = bank_cfg.get("render_mode", "auto") != "static"
    exclude_patterns = bank_cfg.get("exclude_path_patterns", [])

    urls = set()
    urls |= sitemap_urls(base_url, fetcher)
    urls |= bfs_discover(
        base_url, seed_paths, fetcher, max_depth=2, max_pages=max_pages,
        use_js_fallback=use_js_fallback,
    )

    if exclude_patterns:
        before = len(urls)
        urls = {u for u in urls if not any(p in u for p in exclude_patterns)}
        if before != len(urls):
            logger.info(
                "%s: exclude_path_patterns ile %d URL elendi",
                bank_cfg.get("id", base_url), before - len(urls),
            )

    logger.info(
        "%s: sitemap+bfs toplam %d aday kampanya URL'i", bank_cfg.get("id", base_url), len(urls)
    )
    return urls
