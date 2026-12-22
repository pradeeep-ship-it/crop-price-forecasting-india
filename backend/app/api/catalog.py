"""Catalog endpoints: states, crops, markets.

These read from the database and return an empty list until ingestion has
populated it — no hard-coded catalogue is presented as real data.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Crop, DailyPrice, Market, State
from app.db.session import get_db
from app.schemas.api import CropOut, MarketOut, StateOut

router = APIRouter(tags=["catalog"])


@router.get("/states", response_model=list[StateOut])
def list_states(db: Session = Depends(get_db)) -> list[State]:
    return list(db.scalars(select(State).order_by(State.name)))


@router.get("/crops", response_model=list[CropOut])
def list_crops(db: Session = Depends(get_db)) -> list[Crop]:
    return list(db.scalars(select(Crop).order_by(Crop.name)))


@router.get("/markets", response_model=list[MarketOut])
def list_markets(
    state_id: int | None = Query(default=None, gt=0),
    district_id: int | None = Query(default=None, gt=0),
    crop_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[Market]:
    stmt = select(Market).order_by(Market.name).limit(limit)
    if state_id is not None:
        stmt = stmt.where(Market.state_id == state_id)
    if district_id is not None:
        stmt = stmt.where(Market.district_id == district_id)
    if crop_id is not None:
        # Only markets that actually have price records for this crop.
        stmt = stmt.join(DailyPrice, DailyPrice.market_id == Market.id).where(
            DailyPrice.crop_id == crop_id
        ).distinct()
    return list(db.scalars(stmt))
