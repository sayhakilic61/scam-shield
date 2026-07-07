"""
SCAM-SHIELD API + dashboard sunucusu.

- Dashboard'u (statik) kök yolda sunar.
- İşlemleri skorlar (özel işlem ya da hazır senaryo).
- Skorlanan her işlemi bir olay akışına (Redis stream) yazar -> canlı akış.
- Redis erişilemezse bellek-içi tampona düşer; uygulama yine de çalışır (dayanıklılık).

Redis host'a HİÇ port açmaz; yalnızca iç ağdadır. Dashboard tek host portu kullanır.
"""

from __future__ import annotations

import os
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .scoring import Transaction, score_transaction
from .scenarios import PROFILES, SCENARIOS, get_profile, get_scenario

REDIS_URL = os.getenv("REDIS_URL", "redis://scam-shield-redis:6379/0")
STREAM_KEY = "scam:events"
STREAM_MAXLEN = 200

STATIC_DIR = Path(__file__).parent / "static"

# Bellek-içi yedek tampon (redis yoksa)
_mem_feed: deque[dict] = deque(maxlen=STREAM_MAXLEN)
_redis = None  # type: Optional[Any]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _redis
    try:
        import redis.asyncio as aioredis
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
        await _redis.ping()
    except Exception:
        _redis = None  # sessizce bellek tamponuna düş
    yield
    if _redis is not None:
        try:
            await _redis.aclose()
        except Exception:
            pass


app = FastAPI(title="Scam-Shield", version="1.0.0", lifespan=lifespan)


class TxnIn(BaseModel):
    user_id: str = "ayse_emekli"
    beneficiary_id: str = "yeni_alici"
    amount: float = 1000.0
    hour: int = 12
    beneficiary_category: str = "domestic"
    beneficiary_account_age_days: int = 365
    beneficiary_flagged_mule: bool = False
    remote_access_active: bool = False
    narrative: str = ""
    session_minutes: int = 3


async def _publish(event: dict) -> None:
    """Olayı akışa yaz (redis varsa stream, yoksa bellek)."""
    _mem_feed.appendleft(event)
    if _redis is not None:
        try:
            flat = {k: (str(v) if not isinstance(v, str) else v) for k, v in event.items()}
            await _redis.xadd(STREAM_KEY, flat, maxlen=STREAM_MAXLEN, approximate=True)
        except Exception:
            pass  # bellek tamponu zaten güncel


def _score(txn_in: TxnIn) -> dict:
    profile = PROFILES.get(txn_in.user_id) or get_profile("ayse_emekli")
    txn = Transaction(
        user_id=txn_in.user_id,
        beneficiary_id=txn_in.beneficiary_id,
        amount=txn_in.amount,
        hour=txn_in.hour,
        beneficiary_category=txn_in.beneficiary_category,
        beneficiary_account_age_days=txn_in.beneficiary_account_age_days,
        beneficiary_flagged_mule=txn_in.beneficiary_flagged_mule,
        remote_access_active=txn_in.remote_access_active,
        narrative=txn_in.narrative,
        session_minutes=txn_in.session_minutes,
    )
    decision = score_transaction(txn, profile)
    return decision.to_dict()


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "redis": _redis is not None}


@app.get("/api/scenarios")
async def list_scenarios() -> dict:
    return {
        "scenarios": [
            {"id": s["id"], "label": s["label"], "type": s["type"], "expected": s["expected"]}
            for s in SCENARIOS
        ]
    }


@app.post("/api/score")
async def score(txn_in: TxnIn) -> JSONResponse:
    result = _score(txn_in)
    event = {
        "ts": int(time.time()),
        "user_id": txn_in.user_id,
        "beneficiary_id": txn_in.beneficiary_id,
        "amount": txn_in.amount,
        "score": result["score"],
        "band": result["band"],
        "typology": result["typology"],
    }
    await _publish(event)
    return JSONResponse({"input": txn_in.model_dump(), "result": result})


@app.post("/api/scenario/{scenario_id}")
async def run_scenario(scenario_id: str) -> JSONResponse:
    s = get_scenario(scenario_id)
    if s is None:
        return JSONResponse({"error": f"bilinmeyen senaryo: {scenario_id}"}, status_code=404)
    txn: Transaction = s["txn"]
    profile = get_profile(s["profile"])
    decision = score_transaction(txn, profile)
    result = decision.to_dict()
    event = {
        "ts": int(time.time()),
        "user_id": txn.user_id,
        "beneficiary_id": txn.beneficiary_id,
        "amount": txn.amount,
        "score": result["score"],
        "band": result["band"],
        "typology": result["typology"],
    }
    await _publish(event)
    return JSONResponse({
        "scenario": {"id": s["id"], "label": s["label"], "type": s["type"], "expected": s["expected"]},
        "result": result,
    })


@app.get("/api/feed")
async def feed(limit: int = 20) -> dict:
    return {"events": list(_mem_feed)[:limit]}


# --- statik dashboard ------------------------------------------------------
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))
