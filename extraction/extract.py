from .classify import classify_kampanya_turu
from .textutils import tr_lower
from .patterns import (
    AMOUNT_PATTERN,
    DATE_NUMERIC_PATTERN,
    DATE_TEXT_PATTERN,
    PCT_PATTERN,
    TAKSIT_PATTERN,
    VADE_PATTERN,
    normalize_amount,
    normalize_percentage,
    parse_date_dmy,
    parse_date_text,
)

CONTEXT_WINDOW = 45

_PCT_TAG_KEYWORDS = [
    ("kar_payi_orani", ["kâr pay", "kar pay"]),
    ("komisyon_orani", ["komisyon"]),
    ("indirim_orani", ["indirim", "iade"]),
]


def _context(text: str, start: int, end: int) -> str:
    a = max(0, start - CONTEXT_WINDOW)
    b = min(len(text), end + CONTEXT_WINDOW)
    return text[a:b].replace("\n", " ").strip()


def _tag_percentage(context: str) -> str:
    # trafilatura HTML tablolarini "|" ile ayrilmis satirlara ceviriyor (orn. vade/
    # maliyet oran tablosu). Boyle bir hucreyi tek bir "kar payi orani" gibi
    # sunmak yanlis olur; ayri bir etiketle isaretleyip anlatim metninden ayirt
    # ederiz (asiri sayida benzer deger, tek bir kampanya gercegi degil, bir
    # tablo hucresidir).
    if "|" in context:
        return "tablo_hucre"
    ctx_l = tr_lower(context)
    for tag, keywords in _PCT_TAG_KEYWORDS:
        if any(k in ctx_l for k in keywords):
            return tag
    return "oran"


def extract_percentages(text: str):
    facts = []
    for m in PCT_PATTERN.finditer(text):
        raw = m.group(1) or m.group(2)
        value = normalize_percentage(raw)
        if value is None:
            continue
        ctx = _context(text, m.start(), m.end())
        facts.append({"tip": _tag_percentage(ctx), "deger": value, "birim": "%", "baglam": ctx})
    return facts


_ODUL_KEYWORDS = ("hediye", "iade", "puan", "ödül", "kazan")
_MASRAF_KEYWORDS = ("masraf", "ücret", "tahsis", "komisyon")

MASRAFSIZ_KEYWORDS = (
    "masrafsız", "masraf alınmı", "masraf alınmadan", "masraf talep edilme",
    "dosya masrafı yok", "dosya masrafı alınmı", "ücretsiz", "ücret alınmı",
    "ücret talep edilme",
)


def extract_amounts(text: str):
    facts = []
    for m in AMOUNT_PATTERN.finditer(text):
        value = normalize_amount(m.group(0))
        if value is None:
            continue
        ctx = _context(text, m.start(), m.end())
        ctx_l = tr_lower(ctx)
        if any(k in ctx_l for k in _ODUL_KEYWORDS):
            tag = "odul_tutari"
        elif any(k in ctx_l for k in _MASRAF_KEYWORDS):
            tag = "masraf_tutari"
        else:
            tag = "tutar"
        facts.append({"tip": tag, "deger": value, "birim": "TL", "baglam": ctx})
    return facts


def extract_masrafsiz_iddia(text: str):
    tl = tr_lower(text)
    for kw in MASRAFSIZ_KEYWORDS:
        idx = tl.find(kw)
        if idx != -1:
            ctx = _context(text, idx, idx + len(kw))
            return [{"tip": "masrafsiz_iddia", "deger": 1, "birim": "bool", "baglam": ctx}]
    return []


def extract_taksit(text: str):
    facts = []
    for m in TAKSIT_PATTERN.finditer(text):
        raw = m.group(1) or m.group(2)
        if not raw:
            continue
        ctx = _context(text, m.start(), m.end())
        facts.append({"tip": "taksit_sayisi", "deger": int(raw), "birim": "taksit", "baglam": ctx})
    return facts


def extract_vade(text: str):
    facts = []
    for m in VADE_PATTERN.finditer(text):
        ctx = _context(text, m.start(), m.end())
        facts.append({"tip": "vade_ay", "deger": int(m.group(1)), "birim": "ay", "baglam": ctx})
    return facts


def extract_dates(text: str):
    dates = set()
    for m in DATE_NUMERIC_PATTERN.finditer(text):
        d = parse_date_dmy(m.group(1), m.group(2), m.group(3))
        if d:
            dates.add(d)
    for m in DATE_TEXT_PATTERN.finditer(text):
        d = parse_date_text(m.group(1), m.group(2), m.group(3))
        if d:
            dates.add(d)
    return sorted(dates)


def extract_record(bank_id: str, url: str, title: str, text: str) -> dict:
    facts = []
    facts += extract_percentages(text)
    facts += extract_amounts(text)
    facts += extract_taksit(text)
    facts += extract_vade(text)
    facts += extract_masrafsiz_iddia(text)

    dates = extract_dates(text)
    kampanya_baslangic = dates[0] if dates else None
    kampanya_bitis = dates[-1] if len(dates) > 1 else None

    return {
        "bank_id": bank_id,
        "url": url,
        "title": title,
        "kampanya_turu": classify_kampanya_turu(url, text),
        "kampanya_baslangic": kampanya_baslangic,
        "kampanya_bitis": kampanya_bitis,
        "tarih_sayisi": len(dates),
        "facts": facts,
    }
