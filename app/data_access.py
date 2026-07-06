import json
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from comparison.engine import CRITERIA, best_fact, load_campaigns

from .constants import BANK_LABELS, HEDEF_KITLE_LABELS

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tyda.db"


def _conn():
    return sqlite3.connect(DB_PATH)


@st.cache_data(ttl=60)
def overview_stats():
    conn = _conn()
    total = conn.execute("SELECT COUNT(*) FROM raw_pages WHERE is_latest=1").fetchone()[0]
    bank_count = conn.execute(
        "SELECT COUNT(DISTINCT bank_id) FROM raw_pages WHERE is_latest=1"
    ).fetchone()[0]
    turu_dagilim = conn.execute(
        "SELECT kampanya_turu, COUNT(*) FROM structured_campaigns GROUP BY kampanya_turu ORDER BY COUNT(*) DESC"
    ).fetchall()
    conn.close()
    return {"toplam": total, "banka_sayisi": bank_count, "turu_dagilim": turu_dagilim}


@st.cache_data(ttl=60)
def bank_counts():
    conn = _conn()
    rows = conn.execute(
        "SELECT bank_id, COUNT(*) FROM raw_pages WHERE is_latest=1 GROUP BY bank_id ORDER BY COUNT(*) DESC"
    ).fetchall()
    conn.close()
    return pd.DataFrame(
        [{"Banka": BANK_LABELS.get(b, b), "Kayıt Sayısı": c} for b, c in rows]
    )


@st.cache_data(ttl=60)
def hedef_kitle_distribution():
    conn = _conn()
    rows = conn.execute("SELECT hedef_kitle_json FROM llm_enrichment").fetchall()
    conn.close()
    from collections import Counter

    c = Counter()
    for (hj,) in rows:
        for tag in json.loads(hj or "[]"):
            c[tag] += 1
    return pd.DataFrame(
        [{"Hedef Kitle": HEDEF_KITLE_LABELS.get(k, k), "Kampanya Sayısı": v} for k, v in c.most_common()]
    )


def comparison_table(kampanya_turu: str, hedef_kitle: str | None = None):
    """Bir kampanya turu icin banka bazinda karsilastirma tablosu (DataFrame)."""
    conn = _conn()
    campaigns = load_campaigns(conn, kampanya_turu=kampanya_turu, hedef_kitle=hedef_kitle)
    conn.close()

    banks = sorted(set(c["bank_id"] for c in campaigns))
    rows = []
    for bank in banks:
        bank_campaigns = [c for c in campaigns if c["bank_id"] == bank]
        row = {"Banka": BANK_LABELS.get(bank, bank), "Kampanya Sayısı": len(bank_campaigns)}
        for key, tip, pick, label in CRITERIA:
            best = best_fact(bank_campaigns, tip, pick)
            row[label] = f"{best[1]['deger']}{best[1]['birim']}" if best else "—"
        row["Masrafsız İddia"] = sum(1 for c in bank_campaigns if c["masrafsiz"])
        rows.append(row)
    return pd.DataFrame(rows)


def _joined_fact(campaign, tip):
    vals = [f["deger"] for f in campaign["facts"] if f["tip"] == tip]
    return ", ".join(str(v) for v in vals) if vals else ""


def sample_campaigns(kampanya_turu: str | None = None, bank_id: str | None = None, hedef_kitle: str | None = None, limit: int = 20):
    conn = _conn()
    campaigns = load_campaigns(conn, kampanya_turu=kampanya_turu, bank_id=bank_id, hedef_kitle=hedef_kitle)
    conn.close()
    rows = []
    for c in campaigns[:limit]:
        rows.append({
            "Banka": BANK_LABELS.get(c["bank_id"], c["bank_id"]),
            "Başlık": c["title"],
            "Tür": c["kampanya_turu"],
            "Hedef Kitle": ", ".join(HEDEF_KITLE_LABELS.get(t, t) for t in c["hedef_kitle"]),
            "Kâr Payı (%)": _joined_fact(c, "kar_payi_orani"),
            "İndirim (%)": _joined_fact(c, "indirim_orani"),
            "Ödül (TL)": _joined_fact(c, "odul_tutari"),
            "Taksit": _joined_fact(c, "taksit_sayisi"),
            "Vade (ay)": _joined_fact(c, "vade_ay"),
            "Masraf (TL)": _joined_fact(c, "masraf_tutari"),
            "Masrafsız İddia": "Evet" if c["masrafsiz"] else "",
            "Özet": c["kampanya_ozeti"],
            "Kaynak": c["url"],
        })
    return pd.DataFrame(rows), len(campaigns)
