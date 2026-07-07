# 🛡️ Scam-Shield — APP (Yetkili Push) Dolandırıcılık Karar Motoru

> Real-time decision engine for **Authorized Push Payment (APP) fraud** — the scam class where the victim authorizes the payment themselves, so credential, device and OTP checks all pass.

Klasik fraud sistemleri **yetkisiz** işlemi (çalıntı kart) yakalar. Bu motor sektörün asıl çözemediği yere odaklanır: kurbanın **kendi eliyle** yaptığı, teknik olarak meşru ama scam olan anlık ödemeyi — para geri döndürülemez rayda gitmeden yakalamak.

---

## Neden bu problem hâlâ açık?

APP scam'de kimlik doğru, cihaz doğru, OTP doğru, rıza var — bu yüzden credential/device/velocity sinyalleri **hiç tetiklenmez**. İşlem "temiz" görünür. Tespit için işlemin *anlamına* bakmak gerekir: davranışsal sapma, alıcı riski, manipülasyon imzaları. Üstüne, anlık ödemede karar penceresi saniyelerle sınırlı ve işlem geri döndürülemez. Sektör bunu yeni yeni ele alıyor; hazır, protokol-farkında bir çözüm standardı yok.

## Yaklaşım: iki değil, **üç** çıktı

| Bant | Skor | Aksiyon |
|------|------|---------|
| **ONAY** | 0–39 | Sürtünmesiz geç |
| **DUR-SOR** | 40–69 | Bloklama — bağlama-özel uyarı + cooling-off ile kurbanı uyandır |
| **RED** | 70–100 | Blokla / manuel inceleme |

Fark yaratan yer **DUR-SOR**: işlemi durdurmadan, tespit edilen scam tipolojisine göre (yatırım / teknik-destek / romantik / BEC / resmi-kurum) kullanıcıya özel bir uyarı gösterir ve düşünecek saniyeler kazandırır.

## Açıklanabilirlik

Her karar, hangi sinyalin kaç puan kattığını ağırlıklı bar'larla gösterir: yeni alıcı, tutar anomalisi, gece işlemi, kripto/yurtdışı alıcı, hesap boşaltma, uzaktan erişim (teknik-destek imzası), şüpheli açıklama, bilinen katır listesi eşleşmesi ve yüksek-riskli kombinasyon çarpanı.

## Mimari

```
Dashboard (statik)  ─┐
                     ├─►  FastAPI  ──►  Skorlama motoru (saf, test edilir)
Canlı karar akışı  ◄─┘        │
                              └──►  Redis Stream (iç ağ) — redis düşse bellek tamponuna düşer
```

- **Skorlama motoru saftır** → redis/ağ olmadan deterministik test edilir.
- **Dayanıklı**: Redis erişilemezse uygulama bellek-içi tamponla çalışmaya devam eder.

## Güvenli kurulum

```bash
cp .env.example .env
./preflight.sh                 # port/isim/DNS çakışması kontrolü — kurulumdan ÖNCE
docker compose up -d --build
./verify.sh                    # subnet + sağlık kontrolü — kurulumdan SONRA
```

Dashboard: `http://<host>:8092` (port `.env`'den ayarlanır).

**Ağ güvenliği:** yalnızca dashboard portu host'a açılır; Redis yalnız iç ağdadır; `network_mode: host` kullanılmaz; DNS (53) portuna dokunulmaz; ağ subnet'i sabitlenmez (Docker çakışmasız aralık seçer).

## Testler

```bash
python -m pytest tests/ -v
```

Skorlama motoru için birim testleri + tüm demo senaryolarının doğru banda düştüğünü doğrulayan senaryo testleri (fazla-bloklama regresyon testi dahil).

---

*Bu depo, gerçek banka verisi/altyapısı olmadan sentetik senaryolarla çalışan bir referans/gösterim projesidir.*
