BANK_LABELS = {
    "albaraka": "Albaraka Türk",
    "kuveytturk": "Kuveyt Türk",
    "turkiyefinans": "Türkiye Finans",
    "vakifkatilim": "Vakıf Katılım",
    "ziraatkatilim": "Ziraat Katılım",
    "emlakkatilim": "Türkiye Emlak Katılım",
    "dunyakatilim": "Dünya Katılım",
    "hayatfinans": "Hayat Finans",
    "tombank": "T.O.M. Bank",
}

BANK_IDS = list(BANK_LABELS.keys())

KAMPANYA_TURLERI = [
    "Kart Kampanyası",
    "Yeni Müşteri Kampanyası",
    "Alışveriş Puanı Kampanyası",
    "Finansman Kampanyası",
    "Yatırım Ürünü Kampanyası",
    "Taşıt Finansmanı Kampanyası",
    "İhtiyaç Finansmanı Kampanyası",
    "Konut Finansmanı Kampanyası",
    "Diğer / Genel Kampanya",
]

HEDEF_KITLE_LABELS = {
    "yeni_musteri": "Yeni Müşteri",
    "mevcut_musteri": "Mevcut Müşteri",
    "esnaf_ciftci_kobi": "Esnaf / Çiftçi / KOBİ",
    "kurumsal_ticari": "Kurumsal / Ticari",
    "maas_musterisi": "Maaş Müşterisi",
    "genel": "Genel",
}

# key -> (facts_json 'tip' degeri, en iyi yon, gosterim etiketi, birim)
CRITERIA_INFO = {
    "kar_payi_orani": ("min", "Kâr Payı Oranı", "%"),
    "indirim_orani": ("max", "İndirim Oranı", "%"),
    "odul_tutari": ("max", "Ödül Tutarı", "TL"),
    "vade_ay": ("max", "Vade", "ay"),
    "masraf_tutari": ("min", "Masraf", "TL"),
}
