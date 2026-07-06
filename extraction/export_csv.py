"""Yapilandirilmis (regex+LLM ile cikarilmis) kampanya verisini tek bir duz
CSV dosyasina aktarir - Excel'de dogrudan acilip incelenebilir."""
import csv
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"
OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "exports" / "kampanyalar_tam.csv"

BANK_LABELS = {
    "albaraka": "Albaraka Türk", "kuveytturk": "Kuveyt Türk", "turkiyefinans": "Türkiye Finans",
    "vakifkatilim": "Vakıf Katılım", "ziraatkatilim": "Ziraat Katılım",
    "emlakkatilim": "Türkiye Emlak Katılım", "dunyakatilim": "Dünya Katılım",
    "hayatfinans": "Hayat Finans", "tombank": "T.O.M. Bank",
}

HEDEF_KITLE_LABELS = {
    "yeni_musteri": "Yeni Müşteri", "mevcut_musteri": "Mevcut Müşteri",
    "esnaf_ciftci_kobi": "Esnaf/Çiftçi/KOBİ", "kurumsal_ticari": "Kurumsal/Ticari",
    "maas_musterisi": "Maaş Müşterisi", "genel": "Genel",
}

FACT_COLUMNS = ["kar_payi_orani", "indirim_orani", "odul_tutari", "taksit_sayisi", "vade_ay", "masraf_tutari"]


def _facts_by_type(facts):
    out = {}
    for f in facts:
        out.setdefault(f["tip"], []).append(f["deger"])
    return out


def run():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT sc.bank_id, sc.title, sc.kampanya_turu, sc.kampanya_baslangic,
                  sc.kampanya_bitis, sc.facts_json, sc.url,
                  le.hedef_kitle_json, le.dolayli_kar_payi_var_mi,
                  le.dolayli_kar_payi_ifade, le.kampanya_ozeti,
                  LENGTH(et.clean_text)
           FROM structured_campaigns sc
           JOIN raw_pages rp ON rp.id = sc.raw_page_id
           JOIN extracted_texts et ON et.raw_page_id = rp.id
           LEFT JOIN llm_enrichment le ON le.raw_page_id = sc.raw_page_id
           ORDER BY sc.bank_id, sc.kampanya_turu"""
    ).fetchall()
    conn.close()

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["Banka", "Başlık", "Kampanya Türü", "Hedef Kitle",
             "Kâr Payı Oranı (%)", "İndirim Oranı (%)", "Ödül Tutarı (TL)",
             "Taksit Sayısı", "Vade (Ay)", "Masraf Tutarı (TL)",
             "Masrafsız İddia Var mı", "Dolaylı Kâr Payı İfadesi",
             "Kampanya Başlangıç", "Kampanya Bitiş", "LLM Özeti",
             "Kaynak URL", "Ham Metin Uzunluğu (karakter)"]
        )

        for (bank_id, title, turu, baslangic, bitis, facts_json, url,
             hedef_json, kar_var, kar_ifade, ozet, metin_uzunluk) in rows:
            facts = json.loads(facts_json)
            by_type = _facts_by_type(facts)
            hedef_tags = json.loads(hedef_json) if hedef_json else []
            hedef_okunur = ", ".join(HEDEF_KITLE_LABELS.get(t, t) for t in hedef_tags)
            masrafsiz = "Evet" if any(ff["tip"] == "masrafsiz_iddia" for ff in facts) else "Hayır"

            def joined(tip):
                vals = by_type.get(tip, [])
                return ", ".join(str(v) for v in vals) if vals else ""

            writer.writerow([
                BANK_LABELS.get(bank_id, bank_id), title, turu, hedef_okunur,
                joined("kar_payi_orani"), joined("indirim_orani"), joined("odul_tutari"),
                joined("taksit_sayisi"), joined("vade_ay"), joined("masraf_tutari"),
                masrafsiz, kar_ifade if kar_var else "",
                baslangic or "", bitis or "", ozet or "",
                url, metin_uzunluk,
            ])

    print(f"Yazildi: {OUT_PATH} ({len(rows)} satir)")
    return OUT_PATH, len(rows)


if __name__ == "__main__":
    run()
