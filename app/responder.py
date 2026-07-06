from comparison.engine import (
    CRITERIA,
    best_fact,
    compare_by_type,
    explain_two_bank_comparison,
    get_connection,
    load_campaigns,
)
from extraction.textutils import tr_lower

from .constants import BANK_LABELS, CRITERIA_INFO
from .nlu import parse_query


def _label(bank_id: str) -> str:
    return BANK_LABELS.get(bank_id, bank_id)


_VOWEL_SUFFIX = {"a": "ın", "ı": "ın", "o": "un", "u": "un", "e": "in", "i": "in", "ö": "ün", "ü": "ün"}


def _iyelik(isim: str) -> str:
    """Bankanın son ünlüsüne göre basit ünlü uyumlu iyelik eki üretir (Kuveyt
    Türk'ün, Vakıf Katılım'ın, Türkiye Finans'ın gibi). Banka adlarımızın
    hepsi ünsüzle bittiği için kaynaştırma harfi gerekmiyor."""
    for ch in reversed(tr_lower(isim)):
        if ch in _VOWEL_SUFFIX:
            return f"{isim}'{_VOWEL_SUFFIX[ch]}"
    return f"{isim}'in"


def _kaynak(url: str) -> str:
    """Bir iddianin dogrulanabilmesi/kaynagina erisilebilmesi icin markdown
    link olarak referans satiri uretir (kullanicinin 'bu is gercekten var mi'
    diyip dogrudan tiklayip kontrol edebilmesi icin)."""
    return f"  \n  🔗 [Kaynağı görüntüle]({url})" if url else ""


def _single_bank_answer(conn, bank_id: str, kampanya_turu: str | None, kriter: str):
    campaigns = load_campaigns(conn, kampanya_turu=kampanya_turu, bank_id=bank_id)
    if not campaigns:
        turu_ifadesi = f"'{kampanya_turu}' kategorisinde " if kampanya_turu else ""
        return f"{_label(bank_id)} için {turu_ifadesi}veri bulunamadı."

    if kriter in CRITERIA_INFO:
        pick, label, _birim = CRITERIA_INFO[kriter]
        result = best_fact(campaigns, kriter, pick)
        if result:
            c, f = result
            return (
                f"{_iyelik(_label(bank_id))} {kampanya_turu or 'kampanyaları'} arasında en iyi "
                f"{tr_lower(label)} değeri: **{f['deger']}{f['birim']}** "
                f"(\"{c['title']}\").{_kaynak(c['url'])}"
            )
        if kriter == "kar_payi_orani":
            dolayli = [c for c in campaigns if c["dolayli_kar_payi_var_mi"]]
            if dolayli:
                c = dolayli[0]
                return (
                    f"{_label(bank_id)} için açık bir kâr payı yüzdesi bulunamadı, ama şu ifade var: "
                    f"\"{c['dolayli_kar_payi_ifade']}\" (\"{c['title']}\").{_kaynak(c['url'])}"
                )
        return f"{_iyelik(_label(bank_id))} {kampanya_turu or 'kampanyalarında'} {tr_lower(label)} bilgisine rastlanmadı."

    ozet_kampanyalar = [c for c in campaigns if c["kampanya_ozeti"]][:3]
    if ozet_kampanyalar:
        madde = "\n".join(
            f"- {c['kampanya_ozeti']}{_kaynak(c['url'])}" for c in ozet_kampanyalar
        )
        return f"{_iyelik(_label(bank_id))} {kampanya_turu or 'öne çıkan'} kampanyalarından bazıları:\n{madde}"
    return f"{_label(bank_id)} için {len(campaigns)} kampanya bulundu ama özet çıkarılamadı."


def _comparison_answer(conn, bank_a: str, bank_b: str, kampanya_turu: str | None):
    if not kampanya_turu:
        return "Karşılaştırma yapabilmem için hangi ürün/kampanya türünde (örn. Kart Kampanyası, İhtiyaç Finansmanı) karşılaştırma istediğinizi belirtir misiniz?"

    items = explain_two_bank_comparison(kampanya_turu, bank_a, bank_b, conn=conn)
    if not items:
        return f"{_label(bank_a)} ve {_label(bank_b)} için '{kampanya_turu}' kategorisinde karşılaştırılabilir veri bulunamadı."

    # explain_two_bank_comparison ham bank_id ile yazar (orn. "kuveytturk daha
    # avantajli"); goruntulenen ada ceviriyoruz. Turkce iyelik eki (bankaX'in)
    # rastgele isimler icin dogru cekilemeyebildigi icin baslikta bundan
    # kacinan bir ifade kullaniyoruz.
    lines = [
        f"{it['text'].replace(bank_a, _label(bank_a)).replace(bank_b, _label(bank_b))}{_kaynak(it['url'])}"
        for it in items
    ]
    header = f"{_label(bank_a)} ve {_label(bank_b)} arasında {kampanya_turu} karşılaştırması:"
    return header + "\n" + "\n".join(f"- {l}" for l in lines)


def _all_bank_answer(conn, kampanya_turu: str | None, kriter: str):
    if not kampanya_turu:
        return "Hangi ürün/kampanya türünde (örn. Kart Kampanyası, İhtiyaç Finansmanı) karşılaştırma istediğinizi belirtir misiniz?"

    result = compare_by_type(kampanya_turu, conn=conn)
    if result["kampanya_sayisi"] == 0:
        return f"'{kampanya_turu}' kategorisinde veri bulunamadı."

    banka_sayisi = len(result["katilimci_bankalar"])
    key_by_tip = {tip: (key, label) for key, tip, _pick, label in CRITERIA}

    if kriter in key_by_tip:
        key, label = key_by_tip[kriter]
        best = result[key]
        if best:
            return (
                f"'{kampanya_turu}' kategorisinde ({banka_sayisi} banka arasında) en iyi "
                f"{tr_lower(label)}: **{_label(best['bank_id'])}** — {best['deger']}{best['birim']} "
                f"(\"{best['title']}\").{_kaynak(best['url'])}"
            )
        if kriter == "kar_payi_orani" and result["dolayli_kar_payi_ipuclari"]:
            ipucu = result["dolayli_kar_payi_ipuclari"][0]
            return (
                f"'{kampanya_turu}' kategorisinde açık bir kâr payı yüzdesi bulunamadı, ama "
                f"{_label(ipucu['bank_id'])} için şu ifade var: \"{ipucu['ifade']}\" (\"{ipucu['title']}\")."
                f"{_kaynak(ipucu.get('url', ''))}"
            )
        return f"'{kampanya_turu}' kategorisinde ({banka_sayisi} banka) {tr_lower(label)} bilgisine rastlanmadı."

    lines = []
    for key, _tip, _pick, label in CRITERIA:
        best = result[key]
        if best:
            lines.append(
                f"En iyi {tr_lower(label)}: {_label(best['bank_id'])} — {best['deger']}{best['birim']} "
                f"(\"{best['title']}\"){_kaynak(best['url'])}"
            )
    if not lines:
        return f"'{kampanya_turu}' kategorisinde ({banka_sayisi} banka) karşılaştırılabilir sayısal veri bulunamadı."
    header = f"'{kampanya_turu}' kategorisinde {banka_sayisi} banka arasında karşılaştırma:"
    return header + "\n" + "\n".join(f"- {l}" for l in lines)


def answer(question: str) -> str:
    try:
        intent = parse_query(question)
    except Exception as e:
        return f"Sorunuzu anlamlandırırken bir hata oluştu: {e}"

    banks = intent.get("bankalar") or []
    kampanya_turu = intent.get("kampanya_turu")
    kampanya_turu = None if kampanya_turu == "belirsiz" else kampanya_turu
    soru_tipi = intent.get("soru_tipi")
    kriter = intent.get("kriter", "genel")

    conn = get_connection()
    try:
        if soru_tipi == "tum_banka_karsilastirma":
            return _all_bank_answer(conn, kampanya_turu, kriter)
        if soru_tipi == "iki_banka_karsilastirma" and len(banks) >= 2:
            return _comparison_answer(conn, banks[0], banks[1], kampanya_turu)
        if banks:
            return _single_bank_answer(conn, banks[0], kampanya_turu, kriter)
        return (
            "Sorunuzda hangi bankayı kastettiğinizi anlayamadım. Lütfen banka adını "
            "(örn. Kuveyt Türk, Albaraka, Ziraat Katılım) belirtir misiniz?"
        )
    finally:
        conn.close()
