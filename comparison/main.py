from .engine import bank_pivot_table, compare_by_type, get_connection

TURLER = [
    "Konut Finansmanı Kampanyası",
    "Taşıt Finansmanı Kampanyası",
    "İhtiyaç Finansmanı Kampanyası",
    "Finansman Kampanyası",
    "Kart Kampanyası",
    "Yatırım Ürünü Kampanyası",
    "Alışveriş Puanı Kampanyası",
    "Yeni Müşteri Kampanyası",
]


def run():
    conn = get_connection()
    for tur in TURLER:
        result = compare_by_type(tur, conn=conn)
        print(f"\n=== {tur} ({result['kampanya_sayisi']} kampanya, {len(result['katilimci_bankalar'])} banka) ===")
        if result["kampanya_sayisi"] == 0:
            continue
        print("  Katılımcı bankalar:", ", ".join(result["katilimci_bankalar"]))
        for key, label in [
            ("en_dusuk_kar_payi", "En düşük kâr payı"),
            ("en_yuksek_indirim", "En yüksek indirim"),
            ("en_yuksek_odul", "En yüksek ödül"),
            ("en_uzun_vade", "En uzun vade"),
            ("en_dusuk_masraf", "En düşük masraf"),
        ]:
            v = result[key]
            if v:
                print(f"  {label}: {v['bank_id']} — {v['deger']}{v['birim']} ({v['title'][:50]})")
            else:
                print(f"  {label}: veri yok")
        print(f"  Masrafsız iddia oranı: %{round((result['masrafsiz_iddia_orani'] or 0)*100)}")
    conn.close()


if __name__ == "__main__":
    run()
