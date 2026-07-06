import json
import logging

import requests

logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:7b-instruct"

# Sartname Bolum 5.2'nin ornekledigi tam problem: "%2,05 kar payi orani" gibi
# acik ifadeler regex ile yakalanir, ama "avantajli kar payi firsati", "ozel
# oranli finansman", "dusuk maliyetli finansman" gibi DOLAYLI ifadeler regex'e
# gorunmez kalir. LLM katmani ozellikle bu bosluk icin var.
SCHEMA = {
    "type": "object",
    "properties": {
        "dolayli_kar_payi_ifadesi": {
            "type": "object",
            "properties": {
                "var_mi": {"type": "boolean"},
                "ifade": {"type": "string"},
            },
            "required": ["var_mi", "ifade"],
        },
        "kar_payi_sayisal": {
            "type": "object",
            "properties": {
                "var_mi": {"type": "boolean"},
                "deger": {"type": "number"},
            },
            "required": ["var_mi", "deger"],
        },
        "vade_sayisal": {
            "type": "object",
            "properties": {
                "var_mi": {"type": "boolean"},
                "ay": {"type": "number"},
            },
            "required": ["var_mi", "ay"],
        },
        "indirim_sayisal": {
            "type": "object",
            "properties": {
                "var_mi": {"type": "boolean"},
                "deger": {"type": "number"},
            },
            "required": ["var_mi", "deger"],
        },
        "hedef_kitle": {
            "type": "array",
            "items": {
                "type": "string",
                "enum": [
                    "yeni_musteri", "mevcut_musteri", "esnaf_ciftci_kobi",
                    "kurumsal_ticari", "maas_musterisi", "genel",
                ],
            },
        },
        "kampanya_ozeti": {"type": "string"},
    },
    "required": [
        "dolayli_kar_payi_ifadesi", "kar_payi_sayisal", "vade_sayisal",
        "indirim_sayisal", "hedef_kitle", "kampanya_ozeti",
    ],
}

PROMPT_TEMPLATE = """Sen bir katılım bankacılığı metin analisti asistanısın. Aşağıdaki kampanya metnini analiz et.

Metin:
\"\"\"{text}\"\"\"

Gorevler:
1. Metinde acik bir yuzde (%) verilmeden, kar payi/finansman oraninin avantajli oldugunu ima eden dolayli bir ifade var mi? (orn: "uygun oranli", "cazip kar orani", "indirimli oran", "dusuk maliyetli"). Varsa tam ifadeyi yaz, yoksa var_mi=false ve ifade="" don.
2. Metinde kar payi oranina dair ACIK bir sayisal deger var mi (orn: "%1,89", "yuzde 2 kar payi", "1.5 oraninda kar payi")? Regex ile kacirilmis olabilecek farkli yazim bicimlerini de dikkate al (sozle yazilmis sayilar, "%" isareti kullanilmadan yazilmis oranlar vb.). Varsa var_mi=true ve deger'i YUZDE ISARETINDEN ONCEKI SAYI olarak yaz (orn: "%1,89" icin deger=1.89; "yuzde 2" icin deger=2; ASLA 0.0189 veya 0.02 gibi ondalik kesire cevirme). Yoksa var_mi=false ve deger=0.
3. Metinde vadeye dair ACIK bir sure var mi (orn: "12 ay vade", "1 yil vadeyle", "24 aya kadar")? Yil cinsinden yazilmissa AY'A CEVIR (orn: "1 yil" -> ay=12, "2 yil" -> ay=24). Varsa var_mi=true ve ay=sayi, yoksa var_mi=false ve ay=0.
4. Metinde indirim oranina dair ACIK bir sayisal deger var mi (orn: "%20 indirim", "yuzde 15 indirimli")? Varsa var_mi=true ve deger'i YUZDE ISARETINDEN ONCEKI SAYI olarak yaz (orn: "%20" icin deger=20), yoksa var_mi=false ve deger=0.
5. Bu kampanyanin hedef kitlesi kim? (yeni_musteri, mevcut_musteri, esnaf_ciftci_kobi, kurumsal_ticari, maas_musterisi, genel - birden fazla secilebilir)
6. Kampanyayi tek cumleyle ozetle.

Sadece JSON dondur."""


def extract_with_llm(text: str, timeout: int = 60):
    """Bir kampanya metnini yerel LLM'e (Ollama/Qwen2.5) gonderip dolayli kar
    payi ifadesi, hedef kitle ve ozet cikarir. Basarisiz olursa None doner
    (cagiran taraf bunu 'LLM katkisi yok' olarak degerlendirmeli, hata
    firlatmamali - toplu isleme sirasinda tek bir kaydin basarisiz olmasi
    tum isi durdurmamali)."""
    prompt = PROMPT_TEMPLATE.format(text=text[:3000])
    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "prompt": prompt,
                "format": SCHEMA,
                "stream": False,
                "options": {"temperature": 0.1},
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        return json.loads(resp.json()["response"])
    except Exception as e:
        logger.warning("LLM cikarimi basarisiz: %s", e)
        return None
