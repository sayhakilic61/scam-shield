"""
Demo profilleri (davranış temelleri) ve senaryolar.

Her senaryo gerçek bir scam tipolojisine karşılık gelir; dashboard bunları
"tek tıkla" oynatır. Amaç: üç bandı (ONAY / DUR-SOR / RED) ve motorun
açıklanabilirliğini net göstermek — ve sistemin fazla bloklamadığını da.
"""

from __future__ import annotations

from .scoring import Transaction, UserProfile

# --- Demo kullanıcı profilleri --------------------------------------------

PROFILES: dict[str, UserProfile] = {
    "ayse_emekli": UserProfile(
        user_id="ayse_emekli",
        avg_amount=800, max_amount=3000,
        known_beneficiaries={"market_a", "eczane_b", "torun_can", "elektrik_faturasi"},
        active_hours=(8, 21),
        ever_crypto=False, ever_international=False,
        balance=42000,
    ),
    "mehmet_esnaf": UserProfile(
        user_id="mehmet_esnaf",
        avg_amount=5000, max_amount=25000,
        known_beneficiaries={"tedarikci_x", "tedarikci_y", "kira_ofis", "muhasebe"},
        active_hours=(7, 22),
        ever_crypto=False, ever_international=True,
        balance=120000,
    ),
    "genc_kullanici": UserProfile(
        user_id="genc_kullanici",
        avg_amount=350, max_amount=1500,
        known_beneficiaries={"arkadas_1", "netflix", "yemek_app"},
        active_hours=(9, 24),
        ever_crypto=True, ever_international=False,
        balance=6000,
    ),
}


# --- Senaryolar ------------------------------------------------------------
# Her biri: (etiket, tipoloji açıklaması, profil_id, Transaction, beklenen bant)

SCENARIOS: list[dict] = [
    {
        "id": "legit_recurring",
        "label": "Normal fatura ödemesi",
        "type": "Meşru / tekrar eden",
        "expected": "ONAY",
        "profile": "ayse_emekli",
        "txn": Transaction(
            user_id="ayse_emekli", beneficiary_id="elektrik_faturasi",
            amount=650, hour=14, beneficiary_category="domestic",
            beneficiary_account_age_days=2000, narrative="elektrik faturasi",
            session_minutes=2,
        ),
    },
    {
        "id": "known_bigger",
        "label": "Bilinen alıcıya biraz yüksek ödeme",
        "type": "Meşru / sınırda (fazla bloklama testi)",
        "expected": "ONAY",
        "profile": "mehmet_esnaf",
        "txn": Transaction(
            user_id="mehmet_esnaf", beneficiary_id="tedarikci_x",
            amount=18000, hour=11, beneficiary_category="domestic",
            beneficiary_account_age_days=1500, narrative="mal odemesi",
            session_minutes=4,
        ),
    },
    {
        "id": "investment_scam",
        "label": "Yatırım dolandırıcılığı",
        "type": "Investment scam",
        "expected": "RED",
        "profile": "ayse_emekli",
        "txn": Transaction(
            user_id="ayse_emekli", beneficiary_id="cryptoxchange_99",
            amount=25000, hour=3, beneficiary_category="crypto",
            beneficiary_account_age_days=45, narrative="yatirim getiri kripto",
            session_minutes=25,
        ),
    },
    {
        "id": "tech_support",
        "label": "Sahte teknik destek / phantom hacker",
        "type": "Tech-support scam",
        "expected": "RED",
        "profile": "ayse_emekli",
        "txn": Transaction(
            user_id="ayse_emekli", beneficiary_id="guvenli_hesap_xy",
            amount=38000, hour=15, beneficiary_category="new_account",
            beneficiary_account_age_days=4, remote_access_active=True,
            narrative="acil guvenli hesaba aktar destek", session_minutes=40,
        ),
    },
    {
        "id": "romance_scam",
        "label": "Romantik dolandırıcılık",
        "type": "Romance scam",
        "expected": "DUR-SOR",
        "profile": "genc_kullanici",
        "txn": Transaction(
            user_id="genc_kullanici", beneficiary_id="intl_partner_7",
            amount=1200, hour=1, beneficiary_category="international",
            beneficiary_account_age_days=60, narrative="bilet gumruk hediye ask",
            session_minutes=15,
        ),
    },
    {
        "id": "bec_scam",
        "label": "Sahte tedarikçi / CEO (BEC)",
        "type": "Business email compromise",
        "expected": "DUR-SOR",
        "profile": "mehmet_esnaf",
        "txn": Transaction(
            user_id="mehmet_esnaf", beneficiary_id="yeni_tedarikci_iban",
            amount=22000, hour=18, beneficiary_category="new_account",
            beneficiary_account_age_days=20, narrative="acil odeme tedarikci degisti",
            session_minutes=6,
        ),
    },
    {
        "id": "mule_hit",
        "label": "Bilinen katır hesabına transfer",
        "type": "Money mule listesi eşleşmesi",
        "expected": "RED",
        "profile": "genc_kullanici",
        "txn": Transaction(
            user_id="genc_kullanici", beneficiary_id="mule_acc_314",
            amount=2800, hour=2, beneficiary_category="domestic",
            beneficiary_account_age_days=12, beneficiary_flagged_mule=True,
            narrative="komisyon gorev", session_minutes=8,
        ),
    },
]


def get_profile(profile_id: str) -> UserProfile:
    return PROFILES[profile_id]


def get_scenario(scenario_id: str) -> dict | None:
    for s in SCENARIOS:
        if s["id"] == scenario_id:
            return s
    return None
