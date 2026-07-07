"""
SCAM-SHIELD skorlama motoru.

Klasik fraud (yetkisiz/çalıntı kart) DEĞİL; yetkili (APP) dolandırıcılığı skorlar.
İşlem teknik olarak meşrudur (kimlik/cihaz/OTP doğru), bu yüzden credential/device
sinyalleri işe yaramaz. Bunun yerine işlemin ANLAMINA bakılır:
davranışsal sapma + bağlam + alıcı riski + anlatı (narrative) imzaları.

Motor saftır (redis/ağ gerektirmez), bu yüzden hızlı ve deterministik test edilebilir.
Her sinyal ağırlıklı puan üretir ve GEREKÇESİYLE döner (açıklanabilirlik).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Bantlar (0-100 skor)
#   0-39  ONAY     -> sürtünmesiz geç
#   40-69 DUR-SOR  -> bloklamadan bağlama-özel uyarı + cooling-off
#   70-100 RED     -> blokla / manuel inceleme
# ---------------------------------------------------------------------------
BAND_APPROVE = "ONAY"
BAND_CHALLENGE = "DUR-SOR"
BAND_BLOCK = "RED"

CHALLENGE_THRESHOLD = 40
BLOCK_THRESHOLD = 70

# Scam anlatı (narrative) sözlüğü — TR + EN imza kelimeler, tipolojiye eşlenir
NARRATIVE_LEXICON: dict[str, list[str]] = {
    "yatirim": ["yatirim", "yatırım", "getiri", "kar payi", "kâr", "invest", "trading",
                "kripto", "crypto", "bitcoin", "coin", "borsa", "forex", "kazanc"],
    "acil_guvenli_hesap": ["acil", "hemen", "güvenli hesap", "guvenli hesap", "safe account",
                           "transfer et", "aktar", "hesabin risk", "hesabın risk", "bloke"],
    "resmi_kurum": ["vergi", "tax", "ceza", "savci", "savcı", "mahkeme", "police", "polis",
                    "sgk", "icra", "government", "resmi"],
    "teknik_destek": ["destek", "support", "anydesk", "teamviewer", "uzaktan", "remote",
                      "teknik", "microsoft", "virus", "virüs", "hesabinizi koruyun"],
    "romantik": ["ask", "aşk", "sevgili", "bilet", "gumruk", "gümrük", "hediye", "acil yardim"],
    "is_ilani": ["is ilani", "iş ilanı", "komisyon", "gorev", "görev", "task", "depozito",
                 "on odeme", "ön ödeme", "kayit ucreti", "kayıt ücreti"],
}

# Tipoloji -> DUR-SOR ekranında kullanıcıya gösterilecek bağlama-özel uyarı
TYPOLOGY_PROMPTS: dict[str, str] = {
    "yatirim": "Yüksek getiri vaadiyle mi bu transferi yapıyorsun? Sana 'garanti kazanç' söyleyen kişiyle tanışmadıysan bir dur.",
    "acil_guvenli_hesap": "Biri seni 'paranı güvenli hesaba aktar' diye acele mi ettirdi? Gerçek bir banka bunu asla istemez.",
    "resmi_kurum": "Bir kurum (vergi/polis/savcılık) seni arayıp ödeme mi istedi? Resmi kurumlar telefonla ödeme istemez.",
    "teknik_destek": "Biri seni arayıp bilgisayarına uzaktan mı bağlandı? Bu klasik bir teknik-destek dolandırıcılığıdır.",
    "romantik": "Hiç yüz yüze görüşmediğin biri için mi ödeme yapıyorsun? Acele ettiriliyorsan bir düşün.",
    "is_ilani": "Bir iş/görev için önden ücret mi yatırıyorsun? Gerçek işveren senden para istemez.",
    "generic": "Bu ödeme normal alışkanlığından farklı görünüyor. Karşı tarafı ve tutarı bir kez daha kontrol et.",
}


@dataclass
class UserProfile:
    """Kullanıcının davranış temeli (baseline)."""
    user_id: str
    avg_amount: float = 500.0
    max_amount: float = 2000.0
    known_beneficiaries: set[str] = field(default_factory=set)
    active_hours: tuple[int, int] = (7, 23)   # normal aktivite penceresi
    ever_crypto: bool = False
    ever_international: bool = False
    balance: float = 10000.0


@dataclass
class Transaction:
    user_id: str
    beneficiary_id: str
    amount: float
    hour: int = 12                     # 0-23
    beneficiary_category: str = "domestic"   # domestic|crypto|international|new_account
    beneficiary_account_age_days: int = 365
    beneficiary_flagged_mule: bool = False
    remote_access_active: bool = False       # tech-support scam imzası (oturumda AnyDesk/TeamViewer vb.)
    narrative: str = ""                      # ödeme açıklaması
    session_minutes: int = 3                 # oturum süresi (uzun = manipülasyon ihtimali)


@dataclass
class Signal:
    code: str
    label: str
    points: int
    detail: str


@dataclass
class Decision:
    score: int
    band: str
    signals: list[Signal]
    typology: str
    challenge_prompt: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "band": self.band,
            "typology": self.typology,
            "challenge_prompt": self.challenge_prompt,
            "signals": [
                {"code": s.code, "label": s.label, "points": s.points, "detail": s.detail}
                for s in self.signals
            ],
        }


def _detect_narrative_typologies(narrative: str) -> list[str]:
    text = (narrative or "").lower()
    hits = []
    for typ, words in NARRATIVE_LEXICON.items():
        if any(w in text for w in words):
            hits.append(typ)
    return hits


def score_transaction(txn: Transaction, profile: UserProfile) -> Decision:
    """İşlemi skorla ve gerekçeli kararı döndür."""
    signals: list[Signal] = []
    # Tipoloji ağırlıkları (davranışsal sinyaller anlatı kelimelerinden güçlüdür)
    typology_scores: dict[str, float] = {}

    def vote(typ: str, weight: float) -> None:
        typology_scores[typ] = typology_scores.get(typ, 0.0) + weight

    # 1) Yeni alıcı — ilk kez bu hesaba ödeme
    is_new_beneficiary = txn.beneficiary_id not in profile.known_beneficiaries
    if is_new_beneficiary:
        signals.append(Signal(
            "NEW_BENEFICIARY", "Yeni alıcı", 18,
            "Bu hesaba daha önce hiç ödeme yapılmamış."))

    # 2) Tutar sapması — baseline'a göre kaç kat
    ratio = txn.amount / max(profile.avg_amount, 1.0)
    amount_anomalous = txn.amount > profile.max_amount and ratio >= 3
    if amount_anomalous:
        signals.append(Signal(
            "AMOUNT_ANOMALY", "Tutar anomalisi", 22,
            f"Tutar normalinin ~{ratio:.1f} katı ({txn.amount:.0f}, ort. {profile.avg_amount:.0f})."))
    elif ratio >= 2:
        signals.append(Signal(
            "AMOUNT_ELEVATED", "Yükselmiş tutar", 10,
            f"Tutar normalinin ~{ratio:.1f} katı."))

    # 3) Zaman anomalisi — aktivite penceresi dışında (özellikle gece)
    lo, hi = profile.active_hours
    outside = not (lo <= txn.hour <= hi)
    if outside and (txn.hour <= 5):
        signals.append(Signal(
            "NIGHT_ACTIVITY", "Gece işlemi", 12,
            f"Saat {txn.hour:02d}:00 — normal aktivite penceresi dışında."))
    elif outside:
        signals.append(Signal(
            "OFF_HOURS", "Alışılmadık saat", 6,
            f"Saat {txn.hour:02d}:00 — normal aktivite penceresi dışında."))

    # 4) Alıcı kategorisi riski
    cat = txn.beneficiary_category
    if cat == "crypto":
        pts = 16 if not profile.ever_crypto else 8
        signals.append(Signal(
            "CRYPTO_BENEFICIARY", "Kripto borsası alıcı", pts,
            "Alıcı bir kripto borsası" + (" — kullanıcı ilk kez kriptoya para gönderiyor." if not profile.ever_crypto else ".")))
        vote("yatirim", 2.0)
    elif cat == "international":
        pts = 12 if not profile.ever_international else 6
        signals.append(Signal(
            "INTL_BENEFICIARY", "Yurtdışı alıcı", pts,
            "Alıcı yurtdışında" + (" — kullanıcı ilk kez uluslararası ödeme yapıyor." if not profile.ever_international else ".")))
    elif cat == "new_account":
        signals.append(Signal(
            "NEW_ACCOUNT_BENEFICIARY", "Yeni açılmış alıcı hesabı", 12,
            "Alıcı hesabı çok yeni açılmış (katır ihtimali)."))

    # 5) Alıcı hesap yaşı (kategoriden bağımsız ek sinyal)
    if txn.beneficiary_account_age_days < 30 and cat != "new_account":
        signals.append(Signal(
            "YOUNG_RECIPIENT", "Genç alıcı hesabı", 8,
            f"Alıcı hesabı {txn.beneficiary_account_age_days} günlük."))

    # 6) Bilinen katır (mule) listesi
    if txn.beneficiary_flagged_mule:
        signals.append(Signal(
            "KNOWN_MULE", "Bilinen katır hesabı", 30,
            "Alıcı, katır (mule) istihbarat listesinde işaretli."))

    # 7) Hesap boşaltma (drain) — bakiyenin büyük yüzdesi
    if profile.balance > 0:
        drain = txn.amount / profile.balance
        if drain >= 0.8:
            signals.append(Signal(
                "ACCOUNT_DRAIN", "Hesap boşaltma", 18,
                f"İşlem bakiyenin ~%{drain*100:.0f}'ini boşaltıyor."))
        elif drain >= 0.5:
            signals.append(Signal(
                "HIGH_DRAIN", "Yüksek bakiye oranı", 8,
                f"İşlem bakiyenin ~%{drain*100:.0f}'ini kullanıyor."))

    # 8) Uzaktan erişim aktif — teknik-destek scam imzası
    if txn.remote_access_active:
        signals.append(Signal(
            "REMOTE_ACCESS", "Uzaktan erişim aktif", 22,
            "Oturumda uzaktan erişim (AnyDesk/TeamViewer vb.) tespit edildi."))
        vote("teknik_destek", 3.0)

    # 9) Uzun oturum — manipülasyon/telefonda yönlendirme ihtimali
    if txn.session_minutes >= 20:
        signals.append(Signal(
            "LONG_SESSION", "Uzun oturum", 6,
            f"Oturum {txn.session_minutes} dk — telefonda yönlendirme ihtimali."))

    # 10) Anlatı (narrative) imzaları
    narrative_typologies = _detect_narrative_typologies(txn.narrative)
    if narrative_typologies:
        for nt in narrative_typologies:
            vote(nt, 1.0)
        signals.append(Signal(
            "NARRATIVE_FLAG", "Şüpheli açıklama", 10,
            "Ödeme açıklamasında scam imzası ifadeler var: " + ", ".join(narrative_typologies) + "."))

    # 11) Kombinasyon çarpanı — tekil sinyaller birleşince scam ihtimali katlanır
    combo_bonus = 0
    if is_new_beneficiary and amount_anomalous and cat in ("crypto", "international", "new_account"):
        combo_bonus = 15
        signals.append(Signal(
            "HIGH_RISK_COMBO", "Yüksek riskli kombinasyon", combo_bonus,
            "İlk kez + yüksek tutar + riskli alıcı bir arada."))

    raw = sum(s.points for s in signals)
    score = max(0, min(100, raw))

    if score >= BLOCK_THRESHOLD:
        band = BAND_BLOCK
    elif score >= CHALLENGE_THRESHOLD:
        band = BAND_CHALLENGE
    else:
        band = BAND_APPROVE

    # Kesin kural: doğrulanmış katır (mule) listesi eşleşmesi otoriterdir -> her zaman RED
    if txn.beneficiary_flagged_mule:
        band = BAND_BLOCK

    # Baskın tipolojiyi seç: en yüksek ağırlık; beraberlikte sabit öncelik sırası (deterministik)
    typology = "generic"
    if typology_scores:
        priority = ["teknik_destek", "resmi_kurum", "yatirim",
                    "acil_guvenli_hesap", "romantik", "is_ilani"]
        rank = {t: i for i, t in enumerate(priority)}
        typology = max(
            typology_scores.items(),
            key=lambda kv: (kv[1], -rank.get(kv[0], 99)),
        )[0]

    prompt = TYPOLOGY_PROMPTS.get(typology, TYPOLOGY_PROMPTS["generic"])
    # Sadece DUR-SOR/RED bantlarında anlamlı; ONAY'da boş bırakılır
    challenge_prompt = prompt if band != BAND_APPROVE else ""

    # Sinyalleri puana göre büyükten küçüğe sırala (dashboard için)
    signals.sort(key=lambda s: s.points, reverse=True)

    return Decision(
        score=score,
        band=band,
        signals=signals,
        typology=typology if band != BAND_APPROVE else "none",
        challenge_prompt=challenge_prompt,
    )
