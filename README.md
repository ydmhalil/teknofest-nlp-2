# Katılım Bankacılığı Kampanya Analizi

Türkiye'deki katılım bankalarının (faizsiz/İslami finans prensiplerine göre çalışan
bankalar) resmî web sitelerinden kampanya ve ürün metinlerini otomatik olarak toplayan,
finansal bilgileri (kâr payı oranı, vade, taksit, ödül, hedef kitle vb.) çıkaran,
bankaları karşılaştırılabilir hale getiren ve bunu bir dashboard + chatbot üzerinden
sunan uçtan uca bir NLP sistemi.

> Bu proje başlangıçta TEKNOFEST Yapay Zeka Dil Ajanları Yarışması kapsamında bir
> senaryo çözümü olarak geliştirildi; şu an bağımsız bir portfolyo/araştırma projesi
> olarak devam ediyor.

## Neden

Katılım bankaları aynı bilgiyi ("faiz" yerine "kâr payı", "kredi" yerine "finansman")
farklı terminoloji ve farklı ifade biçimleriyle sunuyor — biri "%1,89 kâr payı oranı"
derken bir diğeri "uygun oranlı finansman" diyebiliyor. Bu proje bu doğal dil metinlerini
otomatik olarak anlamlandırıp, karşılaştırılabilir yapılandırılmış veriye dönüştürüyor.

## Mimari

```
scraper/        → 9 katılım bankasının web sitesinden kampanya metinlerini toplar
                  (sitemap + BFS keşif, statik/JS otomatik geçiş, trafilatura ile
                  temiz metin çıkarımı)
                  ↓
extraction/     → Regex ile kâr payı, tutar, taksit, vade, tarih çıkarımı ve
                  kampanya türü sınıflandırma + yerel LLM (Ollama/Qwen2.5) ile
                  dolaylı ifadeler, hedef kitle ve özet çıkarımı
                  ↓
comparison/     → Bankalar arası kriter bazlı karşılaştırma motoru
                  (en düşük kâr payı, en yüksek ödül/indirim, en uzun vade, en düşük masraf)
                  ↓
app/            → Streamlit dashboard (banka/kampanya türü karşılaştırma tabloları,
                  CSV export) + LLM destekli chatbot (niyet çözme + veritabanından
                  temellendirilmiş cevap)
```

Veri, her aşamanın kendi tablosuna yazdığı tek bir SQLite dosyasında (`data/tyda.db`)
tutulur: `raw_pages` → `extracted_texts` → `structured_campaigns` + `llm_enrichment`.

## Teknoloji

- **Toplama:** `requests`, `BeautifulSoup`, `Playwright` (JS render gerektiren sayfalar için), `trafilatura`
- **Çıkarım:** Python `re` (regex) + [Ollama](https://ollama.com) üzerinden **Qwen2.5-7B-Instruct** (tamamen yerel/on-premise, dış API çağrısı yok)
- **Arayüz:** [Streamlit](https://streamlit.io)
- **Depolama:** SQLite

## Kurulum

```bash
pip install -r requirements.txt
playwright install chromium

# Yerel LLM icin (https://ollama.com adresinden Ollama'yi kurun)
ollama pull qwen2.5:7b-instruct
```

## Kullanım

```bash
# 1) Veri toplama (bankaya gore, ornek):
python -m scraper.main --bank kuveytturk

# 2) Kural tabanli bilgi cikarimi:
python -m extraction.main

# 3) LLM zenginlestirmesi (hedef kitle, dolayli ifadeler, ozet):
python -m extraction.llm_main

# 4) Karsilastirma motorunu komut satirindan dene:
python -m comparison.main

# 5) Dashboard + chatbot:
streamlit run app/Anasayfa.py
```

`config/banks.yaml` dosyası hedef bankaların listesini ve site-özel ayarlarını
(render modu, keşif başlangıç yolları, hariç tutulan yollar) içerir — BDDK'nın resmî
[katılım bankaları listesi](https://www.bddk.org.tr/Kurulus/Liste/77)nden türetilmiştir.

## Veri hakkında not

`data/` klasörü (toplanan kampanya metinleri, veritabanı, CSV export'ları) bu repoya
**dahil edilmemiştir** — içerik bankaların kendi kampanya metinlerini barındırdığı için
toplu halde yeniden dağıtmak yerine, herkesin kendi ortamında yukarıdaki adımlarla
kendi veri setini oluşturması tercih edilmiştir. Kod tamamen açık kaynaktır (bkz. `LICENSE`).

## Örnek sonuçlar

885 kampanya kaydı, 9 bankadan toplanıp işlendiğinde:

| Alan | Kapsam |
|---|---|
| Kampanya tarihi (en az biri) | %87 |
| TL tutarı | %52 |
| Taksit sayısı | %23 |
| Hedef kitle (LLM ile) | %100 |
| Kâr payı sinyali (regex + LLM birleşik) | %5.8 |

Chatbot örneği:

```
Soru: Kart kampanyalarında hangi banka en düşük kâr payı sunuyor?
Cevap: 'Kart Kampanyası' kategorisinde (9 banka arasında) en iyi kâr payı oranı:
       Kuveyt Türk — %1.99 ("...")
```

## Lisans

MIT — bkz. [LICENSE](LICENSE).
