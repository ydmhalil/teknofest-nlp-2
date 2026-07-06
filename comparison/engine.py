import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"

# Sartnamenin Bolum 5.7'de istedigi karsilastirma kriterleri, hangi cikarim
# etiketine ve hangi yone (min/max daha iyi) karsilik geldigi.
CRITERIA = [
    ("en_dusuk_kar_payi", "kar_payi_orani", "min", "Kâr Payı Oranı"),
    ("en_yuksek_indirim", "indirim_orani", "max", "İndirim Oranı"),
    ("en_yuksek_odul", "odul_tutari", "max", "Ödül Tutarı"),
    ("en_uzun_vade", "vade_ay", "max", "Vade"),
    ("en_dusuk_masraf", "masraf_tutari", "min", "Masraf"),
]


def get_connection():
    return sqlite3.connect(DB_PATH)


def load_campaigns(conn, kampanya_turu=None, bank_id=None, hedef_kitle=None):
    """Kural-tabanli 'facts' (structured_campaigns) ile LLM zenginlestirmesini
    (llm_enrichment: hedef kitle, dolayli kar payi ifadesi, ozet) birlestirerek
    kampanya listesi dondurur."""
    q = (
        "SELECT sc.id, sc.bank_id, sc.url, sc.title, sc.kampanya_turu, "
        "sc.kampanya_baslangic, sc.kampanya_bitis, sc.facts_json, "
        "le.hedef_kitle_json, le.dolayli_kar_payi_var_mi, le.dolayli_kar_payi_ifade, "
        "le.kampanya_ozeti, le.kar_payi_sayisal_var_mi, le.kar_payi_sayisal_deger "
        "FROM structured_campaigns sc "
        "LEFT JOIN llm_enrichment le ON le.raw_page_id = sc.raw_page_id"
    )
    clauses, params = [], []
    if kampanya_turu:
        clauses.append("sc.kampanya_turu = ?")
        params.append(kampanya_turu)
    if bank_id:
        clauses.append("sc.bank_id = ?")
        params.append(bank_id)
    if clauses:
        q += " WHERE " + " AND ".join(clauses)

    campaigns = []
    for row in conn.execute(q, params).fetchall():
        hedef_kitle_tags = json.loads(row[8]) if row[8] else []
        if hedef_kitle and hedef_kitle not in hedef_kitle_tags:
            continue
        facts = json.loads(row[7])

        # Regex hicbir kar_payi_orani bulamadiysa, LLM'in metinden dogrudan
        # cikardigi sayisal degeri (regex'in kacirdigi yazim bicimleri icin
        # yedek yol) sentetik bir fact olarak ekliyoruz - boylece best_fact()
        # ve tum karsilastirma mantigi degismeden bunu da degerlendirir.
        if row[12] and not any(f["tip"] == "kar_payi_orani" for f in facts):
            facts = facts + [{
                "tip": "kar_payi_orani", "deger": row[13], "birim": "%",
                "baglam": "", "kaynak": "llm",
            }]

        campaigns.append({
            "id": row[0], "bank_id": row[1], "url": row[2], "title": row[3],
            "kampanya_turu": row[4], "baslangic": row[5], "bitis": row[6],
            "facts": facts,
            "masrafsiz": any(f["tip"] == "masrafsiz_iddia" for f in facts),
            "hedef_kitle": hedef_kitle_tags,
            "dolayli_kar_payi_var_mi": bool(row[9]),
            "dolayli_kar_payi_ifade": row[10] or "",
            "kampanya_ozeti": row[11] or "",
        })
    return campaigns


def best_fact(campaigns, tip, pick="min"):
    """Verilen kampanya listesinde belirli bir fact tipinin en iyi (min/max)
    degerini tasiyan kampanyayi ve fact'i dondurur, yoksa None."""
    best = None
    for c in campaigns:
        for f in c["facts"]:
            if f["tip"] != tip:
                continue
            if best is None or (pick == "min" and f["deger"] < best[1]["deger"]) or (
                pick == "max" and f["deger"] > best[1]["deger"]
            ):
                best = (c, f)
    return best


def _fmt_best(best):
    if not best:
        return None
    c, f = best
    return {
        "bank_id": c["bank_id"], "title": c["title"], "url": c["url"],
        "deger": f["deger"], "birim": f["birim"],
    }


def compare_by_type(kampanya_turu: str, conn=None, hedef_kitle=None):
    """Bolum 5.7'deki karsilastirma kriterlerinin tumunu, bir kampanya turu
    icindeki TUM bankalar arasinda hesaplar. hedef_kitle verilirse (orn.
    'yeni_musteri') sadece o kitleye yonelik kampanyalarla sinirlar (Bolum
    5.3 'Hedef Kitle Bilgileri' kirilimi)."""
    own = conn is None
    conn = conn or get_connection()
    campaigns = load_campaigns(conn, kampanya_turu=kampanya_turu, hedef_kitle=hedef_kitle)

    result = {
        "kampanya_turu": kampanya_turu,
        "hedef_kitle_filtresi": hedef_kitle,
        "kampanya_sayisi": len(campaigns),
        "katilimci_bankalar": sorted(set(c["bank_id"] for c in campaigns)),
    }
    for key, tip, pick, _label in CRITERIA:
        result[key] = _fmt_best(best_fact(campaigns, tip, pick))

    masrafsiz_sayisi = sum(1 for c in campaigns if c["masrafsiz"])
    result["masrafsiz_iddia_orani"] = round(masrafsiz_sayisi / len(campaigns), 3) if campaigns else None

    # Sayisal bir kar payi orani hic bulunamadiysa (regex her zaman
    # yakalayamaz), LLM'in tespit ettigi dolayli ifadeleri niteliksel bir
    # ipucu olarak sun - boylece kategori tamamen "veri yok" gorunmez.
    if result["en_dusuk_kar_payi"] is None:
        dolayli = [c for c in campaigns if c["dolayli_kar_payi_var_mi"]]
        result["dolayli_kar_payi_ipuclari"] = [
            {"bank_id": c["bank_id"], "title": c["title"], "ifade": c["dolayli_kar_payi_ifade"]}
            for c in dolayli
        ]
    else:
        result["dolayli_kar_payi_ipuclari"] = []

    if own:
        conn.close()
    return result


def bank_pivot_table(kampanya_turu: str, conn=None):
    """Sartnamenin Bolum 5.10 ornek tablosuna (Banka | Urun Turu | Kar Payi |
    Vade | Avantaj | Masraf | Sure) benzer, banka bazinda ozet tablo."""
    own = conn is None
    conn = conn or get_connection()
    campaigns = load_campaigns(conn, kampanya_turu=kampanya_turu)

    banks = sorted(set(c["bank_id"] for c in campaigns))
    rows = []
    for bank in banks:
        bank_campaigns = [c for c in campaigns if c["bank_id"] == bank]
        row = {"bank_id": bank, "kampanya_sayisi": len(bank_campaigns)}
        for key, tip, pick, _label in CRITERIA:
            row[key] = _fmt_best(best_fact(bank_campaigns, tip, pick))
        row["masrafsiz_iddia_var_mi"] = any(c["masrafsiz"] for c in bank_campaigns)
        rows.append(row)

    if own:
        conn.close()
    return rows


def _pick_winner(best_a, best_b, pick, bank_a, bank_b):
    """Iki bankanin best_fact sonucundan hangisinin daha iyi oldugunu secer.
    Donus: (kazanan_banka, kazanan_fact) ya da hicbiri yoksa None."""
    if best_a is None and best_b is None:
        return None
    if best_a is None:
        return bank_b, best_b[1]
    if best_b is None:
        return bank_a, best_a[1]
    val_a, val_b = best_a[1]["deger"], best_b[1]["deger"]
    if pick == "min":
        return (bank_a, best_a[1]) if val_a <= val_b else (bank_b, best_b[1])
    return (bank_a, best_a[1]) if val_a >= val_b else (bank_b, best_b[1])


def explain_two_bank_comparison(kampanya_turu: str, bank_a: str, bank_b: str, conn=None):
    """Sartnamenin Bolum 5.10 'Senaryo 2' ornegindeki chatbot cevabina benzer
    dogal dil karsilastirma cikartir: her kriter icin hangi banka daha iyi."""
    own = conn is None
    conn = conn or get_connection()
    camp_a = load_campaigns(conn, kampanya_turu=kampanya_turu, bank_id=bank_a)
    camp_b = load_campaigns(conn, kampanya_turu=kampanya_turu, bank_id=bank_b)

    lines = []
    for key, tip, pick, label in CRITERIA:
        best_a = best_fact(camp_a, tip, pick)
        best_b = best_fact(camp_b, tip, pick)
        winner = _pick_winner(best_a, best_b, pick, bank_a, bank_b)
        if not winner:
            continue
        winner_bank, winner_fact = winner
        lines.append(
            f"{label} açısından {winner_bank} daha avantajlı çünkü değer "
            f"{winner_fact['deger']}{winner_fact['birim']}."
        )

    masrafsiz_a = any(c["masrafsiz"] for c in camp_a)
    masrafsiz_b = any(c["masrafsiz"] for c in camp_b)
    if masrafsiz_a != masrafsiz_b:
        lines.append(f"Masraf avantajı açısından {bank_a if masrafsiz_a else bank_b} öne çıkıyor (masrafsız kampanya iddiası var).")

    if own:
        conn.close()
    return lines
