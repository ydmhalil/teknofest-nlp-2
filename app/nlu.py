import json

import requests

from extraction.llm_extract import MODEL, OLLAMA_URL

from .constants import BANK_IDS, KAMPANYA_TURLERI

SCHEMA = {
    "type": "object",
    "properties": {
        "bankalar": {
            "type": "array",
            "items": {"type": "string", "enum": BANK_IDS},
        },
        "kampanya_turu": {
            "type": "string",
            "enum": KAMPANYA_TURLERI + ["belirsiz"],
        },
        "soru_tipi": {
            "type": "string",
            "enum": ["tek_banka_bilgisi", "iki_banka_karsilastirma", "tum_banka_karsilastirma", "genel_soru"],
        },
        "kriter": {
            "type": "string",
            "enum": ["kar_payi_orani", "indirim_orani", "odul_tutari", "vade_ay", "masraf_tutari", "genel"],
        },
    },
    "required": ["bankalar", "kampanya_turu", "soru_tipi", "kriter"],
}

PROMPT = """Kullanici bir katilim bankaciligi kampanya karsilastirma chatbotuna soru soruyor.

Gecerli banka id'leri: {banks}
Gecerli kampanya turleri: {turler}

Soru: "{question}"

Gorevler:
1. Sorudaki banka adlarini yukaridaki gecerli id listesinden birine esle (orn. "Kuveyt Turk" -> kuveytturk, "Ziraat" -> ziraatkatilim). Soru belirli bankalari isim vererek sormuyorsa (orn. "hangi banka en iyi", "tum bankalar arasinda") bankalar listesini bos birak.
2. Sorudaki urun/kampanya turunu yukaridaki gecerli turlerden birine esle. Belirsizse "belirsiz" don.
3. soru_tipi:
   - tek_banka_bilgisi: sadece 1 banka isimle belirtilip onun hakkinda bilgi isteniyor
   - iki_banka_karsilastirma: tam olarak 2 banka isimle belirtilip birbiriyle kiyaslanıyor ("X mi Y mi daha avantajli")
   - tum_banka_karsilastirma: belirli bir banka ismi verilmeden "hangi banka en iyi/en dusuk/en yuksek", "tum bankalar arasinda", "en avantajlisi hangisi" gibi TUM bankalar arasinda en iyiyi soran sorular
   - genel_soru: yukaridakilerden hicbirine uymuyorsa
4. kriter: kar payi mi (kar_payi_orani), indirim mi (indirim_orani), odul/hediye mi (odul_tutari), vade mi (vade_ay), masraf/ucret mi (masraf_tutari), yoksa net degilse (genel)?

Sadece JSON dondur."""


def parse_query(question: str, timeout: int = 60) -> dict:
    prompt = PROMPT.format(
        banks=", ".join(BANK_IDS),
        turler=", ".join(KAMPANYA_TURLERI),
        question=question,
    )
    resp = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "format": SCHEMA,
            "stream": False,
            "options": {"temperature": 0.0},
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return json.loads(resp.json()["response"])
