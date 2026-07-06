import re
from urllib.parse import urlparse

from .textutils import tr_lower

# Sira onemli: once daha ozel (dar) kategoriler kontrol edilir, sonra genel olanlar.
# Her kategori: (kampanya_turu, url_ipuclari, metin_anahtar_kelimeleri)
_RULES = [
    ("Konut Finansmanı Kampanyası", ["konut", "gayrimenkul"], ["konut finansman", "konut kredisi", "ev sahibi"]),
    ("Taşıt Finansmanı Kampanyası", ["tasit", "arac-finansman", "oto-kampanya", "dinamik-oto"], ["taşıt finansman", "araç finansman", "oto kredisi"]),
    ("İhtiyaç Finansmanı Kampanyası", ["ihtiyac-finansman", "ihtiyac"], ["ihtiyaç finansman"]),
    ("Yatırım Ürünü Kampanyası", ["yatirim", "hisse", "fon-kampanya", "kira-sertifika"], ["yatırım fonu", "hisse senedi", "katılma hesab", "kâr payı oranı ile"]),
    ("Alışveriş Puanı Kampanyası", ["puan", "bonus"], ["altın puan", "bonus kazan", "puan kazan", "bankkart lira"]),
    ("Yeni Müşteri Kampanyası", ["musteri-ol", "yeni-musteri"], ["yeni müşteri", "müşteri olan", "ilk defa"]),
    ("Kart Kampanyası", ["kart-kampanya", "kredi-karti"], ["kredi kartı", "taksit", "indirim"]),
    ("Finansman Kampanyası", ["finansman"], ["finansman", "kâr payı", "kar payı"]),
]

DEFAULT_TUR = "Diğer / Genel Kampanya"


_CORROBORATION_WINDOW = 60
_CORROBORATION_SIGNALS = ("%", "kampanya", "kredi", "faiz", "kâr pay", "kar pay", "vade", "indirim", "taksit")


def _matches_any(text_l: str, phrases) -> bool:
    for p in phrases:
        # Sayfalarda kalan site menusu/footer ("Konut Finansmanları", ya da
        # tekil haliyle "araç finansmanı / konut finansmanı / yatırım fonları"
        # gibi ardisik kategori linkleri) tek basina bir kategori kelimesiyle
        # kampanya sanilmasin diye, yakininda gercek kampanya diline dair bir
        # kanit (%, oran, vade, kampanya vb.) aranir. Salt nav-menu gecisi bu
        # kanitlardan yoksun olur.
        for m in re.finditer(re.escape(p), text_l):
            window = text_l[max(0, m.start() - _CORROBORATION_WINDOW): m.end() + _CORROBORATION_WINDOW]
            if any(sig in window for sig in _CORROBORATION_SIGNALS):
                return True
    return False


def classify_kampanya_turu(url: str, text: str) -> str:
    path = urlparse(url).path.lower()
    text_l = tr_lower(text or "")

    for tur, url_hints, _text_hints in _RULES:
        if any(h in path for h in url_hints):
            return tur

    for tur, _url_hints, text_hints in _RULES:
        if _matches_any(text_l, text_hints):
            return tur

    return DEFAULT_TUR
