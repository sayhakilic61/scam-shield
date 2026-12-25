# 🛡️ Scam-Shield — Yetkili Ödeme Dolandırıcılığı (APP) Karar Motoru

![Lisans](https://img.shields.io/badge/Lisans-T%C3%BCm%20Haklar%C4%B1%20Sakl%C4%B1-8A2BE2)
![python](https://img.shields.io/badge/python-3.12-3776ab)
![fastapi](https://img.shields.io/badge/FastAPI-async-009688)
![redis](https://img.shields.io/badge/Redis-streams-d82c20)
![docker](https://img.shields.io/badge/Docker-compose-2496ed)
![tests](https://img.shields.io/badge/tests-9%2F9%20passing-15803d)

> Real-time decision engine for **Authorized Push Payment (APP) fraud** — the scam class where the victim authorizes the payment themselves, so credential, device and OTP checks all pass.

Klasik dolandırıcılık sistemleri **yetkisiz** işlemi (çalıntı kart) yakalar. Bu motor sektörün asıl çözemediği yere odaklanır: kurbanın **kendi eliyle** yaptığı, teknik olarak meşru ama dolandırıcılık olan anlık ödemeyi — para geri döndürülemez şekilde gitmeden yakalamak.

---

## Neden bu problem hâlâ açık?

APP dolandırıcılığında kimlik doğru, cihaz doğru, OTP doğru, rıza var — bu yüzden credential/device/velocity sinyalleri **hiç tetiklenmez**. İşlem "temiz" görünür. Tespit için işlemin *anlamına* bakmak gerekir: davranışsal sapma, alıcı riski, manipülasyon imzaları. Üstüne, anlık ödemede karar penceresi saniyelerle sınırlı ve işlem geri döndürülemez. Sektör bunu yeni yeni ele alıyor; hazır, protokol-farkında bir çözüm standardı yok.

## Yaklaşım: iki değil, **üç** çıktı

| Bant | Skor | Aksiyon |
|------|------|---------|
| **ONAY** | 0–39 | Sürtünmesiz geç |
| **DUR-SOR** | 40–69 | Bloklama — tipolojiye özel uyarı + cooling-off ile müşteriyi uyandır |
| **RED** | 70–100 | Blokla / manuel inceleme |

Fark yaratan yer **DUR-SOR**: işlemi durdurmadan, tespit edilen dolandırıcılık tipolojisine göre (yatırım / teknik-destek / romantik / BEC / resmi-kurum) müşteriye özel bir uyarı gösterir ve düşünecek saniyeler kazandırır.

## Öne çıkanlar

- **Açıklanabilir skorlama** — her karar, hangi sinyalin kaç puan kattığını ağırlıklı bar'larla gösterir. Kara-kutu değil.
- **Cooling-off müdahalesi** — DUR-SOR bandında müşteriye gösterilecek bağlama-özel uyarı ekranı.
- **Gerçek zamanlı** — FastAPI + Redis Streams akış mimarisi; canlı karar akışı.
- **Dayanıklı** — skorlama çekirdeği saf ve deterministiktir; Redis düşse motor bellek tamponuyla çalışmaya devam eder.
- **Test edilmiş** — 9/9 birim + senaryo testi (fazla-bloklama regresyon testi dahil), hash-seed'den bağımsız deterministik.

## Skorlama sinyalleri

Yeni alıcı · tutar anomalisi (kullanıcı baseline'ına göre) · gece işlemi · kripto/yurtdışı/yeni-hesap alıcı riski · alıcı hesap yaşı · bilinen katır (mule) listesi · hesap boşaltma (drain) · uzaktan erişim (teknik-destek imzası) · uzun oturum · açıklama alanındaki manipülasyon ifadeleri · yüksek-riskli kombinasyon çarpanı.

## Mimari

```
Dashboard (statik)  ─┐
                     ├─►  FastAPI  ──►  Skorlama motoru (saf, test edilir)
Canlı karar akışı  ◄─┘        │
                              └──►  Redis Stream (iç ağ) — redis düşse bellek tamponuna düşer
```

## Proje yapısı

```
scam-shield/
├── api/
│   ├── scoring.py        # skorlama motoru (saf, açıklanabilir)
│   ├── scenarios.py      # kullanıcı profilleri + demo senaryoları
│   ├── main.py           # FastAPI: dashboard + API + akış
│   ├── static/index.html # kurumsal dashboard
│   └── Dockerfile
├── tests/test_scoring.py # birim + senaryo testleri
├── docker-compose.yml    # güvenlik öncelikli (tek port, izole ağ)
├── preflight.sh          # kurulum ÖNCESİ port/isim/DNS kontrolü
└── verify.sh             # kurulum SONRASI subnet + sağlık kontrolü
```

## Güvenli kurulum

```bash
cp .env.example .env
./preflight.sh                 # port/isim/DNS çakışması kontrolü — kurulumdan ÖNCE
docker compose up -d --build
./verify.sh                    # subnet + sağlık kontrolü — kurulumdan SONRA
```

Dashboard: `http://<host>:8092` (port `.env`'den ayarlanır).

**Ağ güvenliği:** yalnızca dashboard portu host'a açılır; Redis yalnız iç ağdadır; `network_mode: host` kullanılmaz; DNS (53) portuna dokunulmaz; ağ subnet'i izole edilir. Bellek/CPU limitleri tanımlıdır.

## Testler

```bash
python -m pytest tests/ -v
```

## Yazar

**Sayha Kılıç** — banka ödeme sistemleri & altyapı mühendisi
[GitHub](https://github.com/sayhakilic61) · [sayha.cloud](https://sayha.cloud)

## Lisans

**Tüm Hakları Saklıdır.** Kod yalnızca görüntüleme ve inceleme içindir; yazılı izin olmadan kopyalanamaz, değiştirilemez, dağıtılamaz veya başka projelerde kullanılamaz. Ayrıntılar ve FSEK uyarısı: [LICENSE](LICENSE).

© 2026 Sayha Kılıç

---

*Bu depo, gerçek banka verisi/altyapısı olmadan sentetik senaryolarla çalışan bir referans/gösterim projesidir.*
