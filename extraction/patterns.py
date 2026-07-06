import re

MONTHS_TR = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "mayis": 5,
    "haziran": 6, "temmuz": 7, "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
    "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
}

# --- Sayi normalizasyonu (Bolum 5.6): "%2,05" / "% 2.05" / "2.05 %" ayni deger olmali ---

def normalize_percentage(raw: str):
    """'%2,05' | '% 2.05' | '2.05 %' -> 2.05 (float). Yuzde isareti disindaki
    tek ayirici ondalik kabul edilir (yuzdelerde binlik ayiraciya gerek olmaz)."""
    s = raw.replace("%", "").strip()
    s = s.replace(",", ".")
    try:
        return round(float(s), 4)
    except ValueError:
        return None


def normalize_amount(raw: str):
    """'500 TL' | '500₺' | '500 Türk Lirası' | '50.000 TL' | '1.250,50 TL' -> float.

    Turkce sayi bicimi: '.' binlik ayiraci, ',' ondalik ayiracidir. Her ikisi de
    varsa son gorulen ayiraci ondalik kabul edilir; sadece '.' varsa ve 3'erli
    gruplar halindeyse binlik ayiraci sayilir.
    """
    s = raw.strip()
    s = re.sub(r"(TL|₺|Türk\s*Lirası|Turk\s*Lirasi)", "", s, flags=re.IGNORECASE)
    s = s.strip().strip("'’").strip()
    s = re.sub(r"\s+", "", s)
    if not s:
        return None

    has_dot = "." in s
    has_comma = "," in s
    try:
        if has_dot and has_comma:
            s = s.replace(".", "").replace(",", ".")
        elif has_comma and not has_dot:
            s = s.replace(",", ".")
        elif has_dot and not has_comma:
            # "50.000" (binlik) mi yoksa "2.05" (ondalik) mi?
            groups = s.split(".")
            if len(groups) > 1 and all(len(g) == 3 for g in groups[1:]):
                s = s.replace(".", "")
            # aksi halde '.' zaten ondalik ayiraci gibi davranir (Python float uyumlu)
        return round(float(s), 2)
    except ValueError:
        return None


def parse_date_dmy(day: str, month: str, year: str):
    try:
        return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
    except ValueError:
        return None


def parse_date_text(day: str, month_name: str, year: str):
    month = MONTHS_TR.get(month_name.lower())
    if not month:
        return None
    try:
        return f"{int(year):04d}-{month:02d}-{int(day):02d}"
    except ValueError:
        return None


PCT_PATTERN = re.compile(r"(?:%\s*(\d{1,3}(?:[.,]\d{1,2})?))|(?:(\d{1,3}(?:[.,]\d{1,2})?)\s*%)")
AMOUNT_PATTERN = re.compile(
    r"(\d{1,3}(?:\.\d{3})*(?:,\d+)?|\d+(?:,\d+)?)\s*(?:TL|₺|Türk\s*Lirası|Turk\s*Lirasi)\b",
    re.IGNORECASE,
)
DATE_NUMERIC_PATTERN = re.compile(r"\b(\d{1,2})[.\-](\d{1,2})[.\-](\d{4})\b")
DATE_TEXT_PATTERN = re.compile(
    r"\b(\d{1,2})\s+(Ocak|Şubat|Subat|Mart|Nisan|Mayıs|Mayis|Haziran|Temmuz|"
    r"Ağustos|Agustos|Eylül|Eylul|Ekim|Kasım|Kasim|Aralık|Aralik)\s+(\d{4})\b",
    re.IGNORECASE,
)
TAKSIT_PATTERN = re.compile(r"(\d{1,2})\s*(?:’|')?\s*(?:e|a|ye|ya)?\s*varan\s*taksit|(\d{1,2})\s*taksit\b", re.IGNORECASE)
VADE_PATTERN = re.compile(r"(\d{1,3})\s*ay(?:a)?\s*(?:kadar|varan)?\s*(?:vade|vadeli|vadeye)", re.IGNORECASE)
