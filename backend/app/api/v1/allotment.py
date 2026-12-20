from __future__ import annotations

from fastapi import APIRouter

from app.schemas.allotment import AllotmentCalculationRequest, AllotmentCalculationResponse
from app.services.allotment_service import calculate_ipo_allotment_probability

router = APIRouter(prefix="/allotment", tags=["Allotment Probability Calculator"])


@router.post("/calculate", response_model=AllotmentCalculationResponse)
def calculate_allotment(payload: AllotmentCalculationRequest) -> AllotmentCalculationResponse:
    return AllotmentCalculationResponse(**calculate_ipo_allotment_probability(payload))
