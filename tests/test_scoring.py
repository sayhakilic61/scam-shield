"""
SCAM-SHIELD birim + senaryo testleri.

Skorlama motoru saf olduğu için redis/ağ olmadan hızlı ve deterministik test edilir.
Her demo senaryosunun doğru banda düştüğünü ve motorun fazla bloklamadığını doğrular.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.scoring import (  # noqa: E402
    Transaction, UserProfile, score_transaction,
    BAND_APPROVE, BAND_CHALLENGE, BAND_BLOCK,
)
from api.scenarios import SCENARIOS, PROFILES, get_profile  # noqa: E402


# --- Senaryo bant testleri -------------------------------------------------

def test_all_scenarios_land_in_expected_band():
    for s in SCENARIOS:
        profile = get_profile(s["profile"])
        decision = score_transaction(s["txn"], profile)
        assert decision.band == s["expected"], (
            f"{s['id']}: beklenen {s['expected']}, gelen {decision.band} (skor={decision.score})"
        )


def test_scenarios_have_reasons():
    # Her ONAY-dışı karar en az bir gerekçe (sinyal) içermeli
    for s in SCENARIOS:
        profile = get_profile(s["profile"])
        decision = score_transaction(s["txn"], profile)
        if decision.band != BAND_APPROVE:
            assert len(decision.signals) >= 1, f"{s['id']} gerekçesiz"


# --- İzole sinyal testleri -------------------------------------------------

def base_profile():
    return UserProfile(
        user_id="u", avg_amount=1000, max_amount=3000,
        known_beneficiaries={"known"}, active_hours=(8, 22),
        balance=20000,
    )


def test_known_beneficiary_normal_is_approved():
    p = base_profile()
    t = Transaction(user_id="u", beneficiary_id="known", amount=900, hour=12,
                    narrative="fatura")
    d = score_transaction(t, p)
    assert d.band == BAND_APPROVE
    assert d.typology == "none"
    assert d.challenge_prompt == ""


def test_known_mule_forces_block():
    p = base_profile()
    t = Transaction(user_id="u", beneficiary_id="x", amount=500, hour=12,
                    beneficiary_flagged_mule=True)
    d = score_transaction(t, p)
    assert d.band == BAND_BLOCK
    assert any(sig.code == "KNOWN_MULE" for sig in d.signals)


def test_remote_access_signals_tech_support_typology():
    p = base_profile()
    t = Transaction(user_id="u", beneficiary_id="new", amount=15000, hour=15,
                    beneficiary_category="new_account", beneficiary_account_age_days=3,
                    remote_access_active=True, narrative="acil guvenli hesaba aktar",
                    session_minutes=35)
    d = score_transaction(t, p)
    assert d.band == BAND_BLOCK
    assert d.typology == "teknik_destek"
    assert d.challenge_prompt  # DUR-SOR/RED'de bağlama-özel uyarı dolu olmalı


def test_new_crypto_high_amount_triggers_combo():
    p = base_profile()
    t = Transaction(user_id="u", beneficiary_id="cx", amount=12000, hour=3,
                    beneficiary_category="crypto", beneficiary_account_age_days=40,
                    narrative="yatirim getiri")
    d = score_transaction(t, p)
    assert d.band == BAND_BLOCK
    assert any(sig.code == "HIGH_RISK_COMBO" for sig in d.signals)
    assert d.typology == "yatirim"


def test_score_bounds():
    p = base_profile()
    # Aşırı riskli işlem 100'ü aşmamalı
    t = Transaction(user_id="u", beneficiary_id="cx", amount=50000, hour=3,
                    beneficiary_category="crypto", beneficiary_account_age_days=1,
                    beneficiary_flagged_mule=True, remote_access_active=True,
                    narrative="acil yatirim guvenli hesap destek", session_minutes=60)
    d = score_transaction(t, p)
    assert 0 <= d.score <= 100
    assert d.band == BAND_BLOCK


def test_moderate_case_is_challenge_not_block():
    # Sınırda bir vaka: DUR-SOR olmalı, RED değil
    p = base_profile()
    t = Transaction(user_id="u", beneficiary_id="new_intl", amount=2500, hour=1,
                    beneficiary_category="international", beneficiary_account_age_days=90,
                    narrative="hediye", session_minutes=12)
    d = score_transaction(t, p)
    assert d.band == BAND_CHALLENGE


def test_signals_sorted_by_points_desc():
    p = base_profile()
    t = Transaction(user_id="u", beneficiary_id="cx", amount=12000, hour=3,
                    beneficiary_category="crypto", beneficiary_account_age_days=40,
                    narrative="yatirim")
    d = score_transaction(t, p)
    pts = [s.points for s in d.signals]
    assert pts == sorted(pts, reverse=True)
