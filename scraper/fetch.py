import logging
import re
import time
from urllib import robotparser
from urllib.parse import urlparse

import requests

_META_CHARSET_RE = re.compile(
    rb'<meta[^>]+charset=["\']?\s*([a-zA-Z0-9_\-]+)', re.IGNORECASE
)

logger = logging.getLogger(__name__)

# Gercek bir tarayici ile ayni imzayi vermek onemli: bazi bankacilik siteleri
# WAF/bot korumasi kullanip 'requests' kutuphanesinin varsayilan TLS/HTTP
# imzasini fark edip yavaslatabiliyor / zaman asimina ugratabiliyor.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
MIN_CONTENT_CHARS = 250
FINANCE_HINTS = (
    "kâr pay", "kar pay", "vade", "taksit", "%", " tl", "₺",
    "finansman", "kampanya", "masraf",
)

_robots_cache = {}


def _robots_allowed(url: str) -> bool:
    parsed = urlparse(url)
    domain = f"{parsed.scheme}://{parsed.netloc}"
    if domain not in _robots_cache:
        rp = robotparser.RobotFileParser()
        rp.set_url(domain + "/robots.txt")
        try:
            rp.read()
        except Exception:
            rp = None
        _robots_cache[domain] = rp
    rp = _robots_cache[domain]
    if rp is None:
        return True
    try:
        return rp.can_fetch(USER_AGENT, url)
    except Exception:
        return True


def _decode_html(resp: requests.Response) -> str:
    """requests, HTTP header'inda charset belirtilmeyen sayfalarda sessizce
    ISO-8859-1'e dusuyor (resp.encoding hep bir sey doner, hicbir zaman None
    olmuyor -> 'or apparent_encoding' fallback'i asla tetiklenmiyor). Bu,
    Turkce siteler icin duz gorunen ama bozuk karakterlere (mojibake) yol
    aciyor. Once HTML'nin kendi <meta charset> beyanina bakiyoruz; yoksa
    chardet tabanli apparent_encoding'e, o da yoksa utf-8'e dusuyoruz."""
    m = _META_CHARSET_RE.search(resp.content[:2048])
    if m:
        try:
            return resp.content.decode(m.group(1).decode("ascii", "ignore"), errors="replace")
        except (LookupError, UnicodeDecodeError):
            pass

    for enc in (resp.apparent_encoding, "utf-8"):
        if not enc:
            continue
        try:
            return resp.content.decode(enc, errors="replace")
        except (LookupError, UnicodeDecodeError):
            continue

    return resp.text


def is_content_sufficient(html: str) -> bool:
    if not html:
        return False
    from .extract_text import clean_text_from_html

    text = clean_text_from_html(html, url="")
    if not text or len(text) < MIN_CONTENT_CHARS:
        return False
    lowered = text.lower()
    return any(hint in lowered for hint in FINANCE_HINTS)


class Fetcher:
    """Bir crawl kosusu boyunca cookie/oturumu (ve varsa tarayici baglamini)
    korur ve tekrar kullanir.

    Neden onemli: bazi bankacilik siteleri ardisik olarak farkli sayfalara
    'sifirdan' baglanti acan istemcileri (her istek yeni TCP/TLS handshake,
    cookie yok) supheli/bot trafigi olarak isaretleyip yavaslatabiliyor ya da
    zaman asimina ugratabiliyor. Oturumu (ve tarayici cookie/baglamini)
    istekler arasinda paylasmak bu riski azaltir ve performansi artirir
    (Playwright icin her sayfada yeniden tarayici acmak yerine tek bir
    tarayici instance'i tekrar kullanilir).
    """

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
            }
        )
        self._playwright_cm = None
        self._browser = None
        self._browser_ctx = None

    def fetch_static(self, url: str, timeout: int = 15, retries: int = 1):
        if not _robots_allowed(url):
            logger.warning("robots.txt geregi atlandi: %s", url)
            return None
        for attempt in range(retries + 1):
            try:
                resp = self.session.get(url, timeout=timeout)
                resp.raise_for_status()
                return _decode_html(resp)
            except requests.RequestException as e:
                if attempt < retries:
                    time.sleep(1.5)
                    continue
                logger.warning("statik cekim basarisiz %s: %s", url, e)
                return None

    def _playwright_ready(self) -> bool:
        if self._browser is not None:
            return True
        try:
            from playwright.sync_api import sync_playwright
        except Exception:
            logger.info("Playwright kurulu degil, JS render fallback devre disi.")
            return False
        try:
            self._playwright_cm = sync_playwright().start()
            self._browser = self._playwright_cm.chromium.launch(headless=True)
            self._browser_ctx = self._browser.new_context(user_agent=USER_AGENT, locale="tr-TR")
            return True
        except Exception as e:
            logger.warning("Playwright baslatilamadi: %s", e)
            return False

    def fetch_with_playwright(self, url: str, timeout: int = 15000):
        if not self._playwright_ready():
            return None
        page = self._browser_ctx.new_page()
        try:
            # 'networkidle' bazi sitelerde (surekli analytics/chat-widget
            # istegi atan) hic tetiklenmiyor ve timeout'a kadar bekletiyor.
            # 'domcontentloaded' + kisa ek bekleme pratikte yeterli ve hizli.
            page.goto(url, timeout=timeout, wait_until="domcontentloaded")
            page.wait_for_timeout(1200)
            return page.content()
        except Exception as e:
            logger.warning("playwright cekimi basarisiz %s: %s", url, e)
            return None
        finally:
            page.close()

    def fetch(self, url: str, render_mode: str = "auto"):
        """render_mode: 'static' | 'js' | 'auto'. Donen: (html, kullanilan_mod)."""
        html = None
        if render_mode in ("static", "auto"):
            html = self.fetch_static(url)
            if html and (render_mode == "static" or is_content_sufficient(html)):
                return html, "static"

        if render_mode in ("js", "auto"):
            js_html = self.fetch_with_playwright(url)
            if js_html:
                return js_html, "js"

        if html:
            return html, "static"
        return None, None

    def close(self):
        try:
            if self._browser:
                self._browser.close()
        finally:
            if self._playwright_cm:
                self._playwright_cm.stop()
