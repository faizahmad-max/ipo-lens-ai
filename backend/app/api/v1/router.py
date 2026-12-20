from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    allotment,
    auth,
    billing,
    health,
    ipos,
    live_routes,
    model_performance,
    news,
    predictions,
    rhp,
    similarity,
    watchlists,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(ipos.router)
api_router.include_router(news.router)
api_router.include_router(predictions.router)
api_router.include_router(similarity.router)
api_router.include_router(allotment.router)
api_router.include_router(rhp.router)
api_router.include_router(model_performance.router)
api_router.include_router(watchlists.router)
api_router.include_router(billing.router)
api_router.include_router(admin.router)
api_router.include_router(live_routes.router)
