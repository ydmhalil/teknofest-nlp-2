import re

import trafilatura
from bs4 import BeautifulSoup

_JSON_UNICODE_ESCAPE_RE = re.compile(r"\\u([0-9a-fA-F]{4})")


def _fix_json_unicode_escapes(text: str) -> str:
    """trafilatura bazen basligi/meta veriyi bir JSON-LD blogundan cikarirken
    kacis dizilerini (orn. \\u0027 -> ') cozmeden birakiyor. Sadece gercek
    \\uXXXX kaliplarini hedefleyen dar bir duzeltme - metnin geri kalanina
    dokunmaz."""
    if "\\u" not in text:
        return text
    return _JSON_UNICODE_ESCAPE_RE.sub(lambda m: chr(int(m.group(1), 16)), text)


def clean_text_from_html(html: str, url: str = "") -> str:
    """Ham HTML'den menu/footer/script gibi bilesenleri atip asil govde metnini dondurur."""
    if not html:
        return ""

    text = trafilatura.extract(
        html,
        url=url or None,
        include_comments=False,
        include_tables=True,
        favor_recall=True,
    )
    if text and len(text) >= 100:
        return _fix_json_unicode_escapes(text.strip())

    return _fix_json_unicode_escapes(_fallback_extract(html))


def _fallback_extract(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def extract_title(html: str, url: str = "") -> str:
    try:
        meta = trafilatura.extract_metadata(html, default_url=url or None)
        if meta and meta.title:
            return _fix_json_unicode_escapes(meta.title.strip())
    except Exception:
        pass

    soup = BeautifulSoup(html, "lxml")
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        return _fix_json_unicode_escapes(h1.get_text(strip=True))
    if soup.title and soup.title.string:
        return _fix_json_unicode_escapes(soup.title.string.strip())
    return ""
