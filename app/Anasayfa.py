import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from app.constants import BANK_LABELS, HEDEF_KITLE_LABELS, KAMPANYA_TURLERI
from app.data_access import (
    bank_counts,
    comparison_table,
    hedef_kitle_distribution,
    overview_stats,
    sample_campaigns,
)

EXPORT_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "exports" / "kampanyalar_tam.csv"

st.set_page_config(page_title="Katılım Bankacılığı Kampanya Panosu", page_icon="🏦", layout="wide")

st.title("🏦 Katılım Bankacılığı Kampanya Panosu")
st.caption("TEKNOFEST Yapay Zeka Dil Ajanları Yarışması · 2. Senaryo — 9 katılım bankasından toplanan, çıkarılan ve karşılaştırılan kampanya verisi")

stats = overview_stats()

col1, col2, col3 = st.columns(3)
col1.metric("Toplam Kampanya Kaydı", stats["toplam"])
col2.metric("Veri Üreten Banka", stats["banka_sayisi"])
col3.metric("Kampanya Türü Sayısı", len(stats["turu_dagilim"]))

st.divider()

left, right = st.columns(2)
with left:
    st.subheader("Banka Başına Kayıt Sayısı")
    st.bar_chart(bank_counts().set_index("Banka"))
with right:
    st.subheader("Hedef Kitle Dağılımı (LLM ile çıkarıldı)")
    hk_df = hedef_kitle_distribution()
    st.bar_chart(hk_df.set_index("Hedef Kitle"))

st.divider()

st.subheader("Kampanya Türüne Göre Banka Karşılaştırması")
st.caption("Şartname Bölüm 5.7 kriterleri: en düşük kâr payı, en yüksek indirim/ödül, en uzun vade, en düşük masraf")

c1, c2 = st.columns([2, 1])
with c1:
    secili_tur = st.selectbox("Kampanya Türü", KAMPANYA_TURLERI)
with c2:
    hedef_secim = st.selectbox(
        "Hedef Kitle (opsiyonel filtre)",
        ["(tümü)"] + list(HEDEF_KITLE_LABELS.keys()),
        format_func=lambda k: "(tümü)" if k == "(tümü)" else HEDEF_KITLE_LABELS[k],
    )
hedef_filtre = None if hedef_secim == "(tümü)" else hedef_secim

df = comparison_table(secili_tur, hedef_kitle=hedef_filtre)
if df.empty:
    st.info("Bu kategori / hedef kitle kombinasyonunda henüz karşılaştırılabilir veri yok.")
else:
    st.dataframe(df, use_container_width=True, hide_index=True)

st.divider()

st.subheader("Kampanya Gözat")
c1, c2, c3 = st.columns(3)
with c1:
    filt_banka = st.selectbox("Banka", ["(tümü)"] + list(BANK_LABELS.keys()), format_func=lambda b: "(tümü)" if b == "(tümü)" else BANK_LABELS[b])
with c2:
    filt_tur = st.selectbox("Tür", ["(tümü)"] + KAMPANYA_TURLERI, key="filt_tur")
with c3:
    filt_hedef = st.selectbox(
        "Hedef Kitle", ["(tümü)"] + list(HEDEF_KITLE_LABELS.keys()),
        format_func=lambda k: "(tümü)" if k == "(tümü)" else HEDEF_KITLE_LABELS[k], key="filt_hedef",
    )

df_sample, toplam = sample_campaigns(
    kampanya_turu=None if filt_tur == "(tümü)" else filt_tur,
    bank_id=None if filt_banka == "(tümü)" else filt_banka,
    hedef_kitle=None if filt_hedef == "(tümü)" else filt_hedef,
    limit=50,
)
st.caption(f"{toplam} kampanya eşleşti, ilk 50 tanesi gösteriliyor.")
st.dataframe(df_sample, use_container_width=True, hide_index=True)

st.download_button(
    "⬇️ Tüm veriyi CSV olarak indir (885 kampanya, tüm alanlar)",
    data=EXPORT_CSV_PATH.read_bytes() if EXPORT_CSV_PATH.exists() else b"",
    file_name="kampanyalar_tam.csv",
    mime="text/csv",
    disabled=not EXPORT_CSV_PATH.exists(),
    help="extraction/export_csv.py ile üretilir; Excel'de doğrudan açılabilir." if EXPORT_CSV_PATH.exists() else "Önce 'python -m extraction.export_csv' çalıştırılmalı.",
)

st.divider()
st.page_link("pages/1_Chatbot.py", label="💬 Chatbot'a git", icon="💬")
