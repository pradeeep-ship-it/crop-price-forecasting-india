"""Sell/hold decision endpoint (calculation over supplied inputs)."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter

from app.schemas.api import SellHoldRequest, SellHoldResponse
from app.services.decision import SellHoldInputs, evaluate_sell_hold

router = APIRouter(tags=["decision"])


@router.post("/decision/sell-hold", response_model=SellHoldResponse)
def sell_hold(payload: SellHoldRequest) -> SellHoldResponse:
    result = evaluate_sell_hold(SellHoldInputs(**payload.model_dump()))
    return SellHoldResponse(**asdict(result))
