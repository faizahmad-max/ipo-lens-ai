from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.audit import record_audit_event
from app.core.compliance import COMPLIANCE_STATE
from app.db.models import (
    APILog,
    AuditLog,
    Company,
    DataSource,
    DocumentExtraction,
    FinancialStatement,
    HistoricalListing,
    IPO,
    ModelVersion,
    ProspectusDocument,
    ProviderToken,
    RiskFactor,
    ScheduledJob,
    User,
    UserSubscription,
)
from app.db.session import get_db
from app.providers.exchange_adapters import AuthorizedExchangeAdapter
from app.providers.indian_api_client import IndianAPIClient, sync_indianapi_ipos
from app.providers.market_data_provider import sync_live_market_indices
from app.providers.news_provider import sync_licensed_financial_news
from app.providers.upstox_client import UpstoxClient
from app.services.gemini_research_service import test_gemini_connection
from app.schemas.admin import (
    AdminIPOUpsertRequest,
    AuditLogOut,
    ComplianceFlagUpdateRequest,
    IngestionSummaryOut,
    ManualVerificationRequest,
)
from app.services.ingestion_service import generate_data_coverage_report, ingest_historical_csv, ingest_historical_file
from app.services.live_sync_service import compute_data_freshness_status, sync_upstox_ipos_by_status
from app.services.ml_automation_service import run_automated_forecast_pipeline
from app.services.rhp_service import extract_and_cross_validate_document, extract_pages_from_file
from app.workers.scheduler import run_job_now

router = APIRouter(prefix="/admin", tags=["Admin & Compliance Control"])


@router.get("/overview")
def admin_overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return {
        "compliance_flags": COMPLIANCE_STATE.to_dict(),
        "counts": {
            "total_ipos": db.query(IPO).count(),
            "pending_verification_financials": db.query(FinancialStatement).filter(FinancialStatement.is_verified.is_(False)).count(),
            "total_users": db.query(User).count(),
            "active_paid_subscriptions": db.query(UserSubscription).filter(UserSubscription.plan_code != "free", UserSubscription.status == "active").count(),
            "model_versions": db.query(ModelVersion).count(),
        },
        "data_sources": [
            {
                "id": ds.id,
                "name": ds.name,
                "source_type": ds.source_type,
                "is_enabled": ds.is_enabled,
                "last_status": ds.last_status,
                "last_error": ds.last_error,
            }
            for ds in db.query(DataSource).all()
        ],
    }


@router.post("/compliance-flags")
def update_compliance_flags(
    payload: ComplianceFlagUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    if payload.private_research_mode is not None:
        COMPLIANCE_STATE.private_research_mode = payload.private_research_mode
    if payload.public_forecasting_enabled is not None:
        COMPLIANCE_STATE.public_forecasting_enabled = payload.public_forecasting_enabled
    if payload.paid_research_enabled is not None:
        COMPLIANCE_STATE.paid_research_enabled = payload.paid_research_enabled
    if payload.demo_mode is not None:
        COMPLIANCE_STATE.demo_mode = payload.demo_mode
    # GMP remains permanently disabled by regulatory policy
    COMPLIANCE_STATE.allow_gmp_features = False

    record_audit_event(
        db,
        action="compliance_flags_updated",
        entity_type="compliance_state",
        user_id=admin.id,
        details=COMPLIANCE_STATE.to_dict(),
    )
    return COMPLIANCE_STATE.to_dict()


@router.post("/ipos")
def admin_upsert_ipo(
    payload: AdminIPOUpsertRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    comp = db.query(Company).filter(Company.slug == payload.slug).first()
    if not comp:
        comp = Company(
            name=payload.company_name,
            slug=payload.slug,
            industry=payload.industry,
            sector=payload.sector,
            business_description=payload.business_description,
            is_simulated_demo=False,
        )
        db.add(comp)
        db.flush()

    ipo = db.query(IPO).filter(IPO.slug == payload.slug).first()
    if not ipo:
        ipo = IPO(
            company_id=comp.id,
            slug=payload.slug,
            board_type=payload.board_type,
            status=payload.status,
            exchange=payload.exchange,
            price_band_low=payload.price_band_low,
            price_band_high=payload.price_band_high,
            lot_size=payload.lot_size,
            total_issue_size_cr=payload.total_issue_size_cr,
            fresh_issue_cr=payload.fresh_issue_cr,
            ofs_cr=payload.ofs_cr,
            is_simulated_demo=False,
            is_published=False,  # Requires manual verification before publishing
        )
        db.add(ipo)
    else:
        ipo.status = payload.status
        ipo.price_band_low = payload.price_band_low
        ipo.price_band_high = payload.price_band_high
        ipo.lot_size = payload.lot_size
        ipo.total_issue_size_cr = payload.total_issue_size_cr

    db.commit()
    db.refresh(ipo)
    record_audit_event(db, action="admin_ipo_upserted", entity_type="ipo", entity_id=ipo.id, user_id=admin.id)
    return {"id": ipo.id, "slug": ipo.slug, "is_published": ipo.is_published}


@router.post("/verify-entity")
def manual_verification_workflow(
    payload: ManualVerificationRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Manual verification workflow required before publishing unverified financial data."""
    now = datetime.now(timezone.utc)
    approved = payload.action == "approve"
    if payload.entity_type == "ipo":
        obj = db.query(IPO).filter((IPO.id == payload.entity_id) | (IPO.slug == payload.entity_id)).first()
        if not obj:
            raise HTTPException(status_code=404, detail="IPO not found.")
        obj.is_published = approved
    elif payload.entity_type == "financial_statement":
        obj = db.query(FinancialStatement).filter(FinancialStatement.id == payload.entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Financial statement not found.")
        obj.is_verified = approved
        obj.data_quality_status = "verified" if approved else "flagged"
        obj.verified_by = admin.id
        obj.verified_at = now
    elif payload.entity_type == "risk_factor":
        obj = db.query(RiskFactor).filter(RiskFactor.id == payload.entity_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Risk factor not found.")
        obj.is_verified = approved
        obj.verified_by = admin.id
        obj.verified_at = now
    else:
        raise HTTPException(status_code=400, detail="Unsupported entity_type.")

    db.commit()
    record_audit_event(
        db,
        action=f"manual_verification_{payload.action}",
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        user_id=admin.id,
        details={"notes": payload.notes},
    )
    return {"ok": True, "entity_type": payload.entity_type, "entity_id": payload.entity_id, "approved": approved}


@router.post("/ingest-csv", response_model=IngestionSummaryOut)
async def admin_ingest_csv(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> IngestionSummaryOut:
    raw = await file.read()
    text = raw.decode("utf-8", errors="ignore")
    summary = ingest_historical_csv(db, text, actor_user_id=admin.id, auto_verify=False)
    return IngestionSummaryOut(**summary)


@router.get("/audit-logs", response_model=List[AuditLogOut])
def get_audit_logs(admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> List[AuditLogOut]:
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()


@router.get("/system-health")
def admin_system_health(admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    sources = db.query(DataSource).all()
    jobs = db.query(ScheduledJob).all()
    token_row = db.query(ProviderToken).filter(ProviderToken.provider == "upstox").first()
    failed_api_cnt = db.query(APILog).filter(APILog.success.is_(False)).count()
    coverage = generate_data_coverage_report(db)
    models = db.query(ModelVersion).order_by(ModelVersion.created_at.desc()).all()

    return {
        "database_healthy": True,
        "compliance_flags": COMPLIANCE_STATE.to_dict(),
        "upstox_token": {
            "configured": bool(token_row),
            "is_expired": token_row.is_expired if token_row else True,
            "expires_at": token_row.expires_at if token_row else None,
        },
        "providers": [
            {
                "id": s.id,
                "name": s.name,
                "source_type": s.source_type,
                "is_enabled": s.is_enabled,
                "last_status": s.last_status,
                "last_error": s.last_error,
                "api_quota_used": s.api_quota_used,
                "api_quota_limit": s.api_quota_limit,
                "token_expires_at": s.token_expires_at,
                "last_sync_at": s.last_sync_at,
                "next_sync_at": s.next_sync_at,
                "freshness": compute_data_freshness_status(
                    s.last_sync_at,
                    provider_error=(s.last_status in {"error", "token_expired"}),
                ),
            }
            for s in sources
        ],
        "scheduled_jobs": [
            {
                "job_name": j.job_name,
                "interval_seconds": j.interval_seconds,
                "market_hours_only": j.market_hours_only,
                "last_run_at": j.last_run_at,
                "next_run_at": j.next_run_at,
                "last_status": j.last_status,
                "last_error": j.last_error,
                "consecutive_failures": j.consecutive_failures,
                "records_processed": j.records_processed,
            }
            for j in jobs
        ],
        "counts": {
            "total_ipos": coverage["total_ipos"],
            "historical_records": coverage["historical_listings_count"],
            "missing_financials": coverage["missing_financials_count"],
            "stale_records": coverage["stale_records_count"],
            "failed_api_requests": failed_api_cnt,
            "pending_document_reviews": db.query(DocumentExtraction).filter(DocumentExtraction.review_status == "pending_review").count(),
        },
        "models": [
            {
                "version_tag": m.version_tag,
                "algorithm_name": m.algorithm_name,
                "board_scope": m.board_scope,
                "is_active_production": m.is_active_production,
                "created_at": m.created_at,
            }
            for m in models
        ],
    }


@router.get("/api-logs")
def get_api_logs(
    limit: int = Query(default=60, ge=1, le=200),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list:
    rows = db.query(APILog).order_by(APILog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "provider": r.provider,
            "endpoint": r.endpoint,
            "method": r.method,
            "status_code": r.status_code,
            "success": r.success,
            "latency_ms": r.latency_ms,
            "error_message": r.error_message,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/sync")
def admin_trigger_sync(
    scope: str = Query(default="all", description="all | open | upcoming | closed | listed | market | news"),
    slug: Optional[str] = Query(default=None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    if slug:
        ipo = db.query(IPO).filter((IPO.slug == slug) | (IPO.id == slug)).first()
        if not ipo or not ipo.external_ipo_id:
            raise HTTPException(status_code=404, detail="IPO not linked to an external Upstox ID.")
        res = UpstoxClient().fetch_ipo_details(db, ipo.external_ipo_id)
        return {"synced": res.success, "error": res.error, "token_expired": res.token_expired}

    results: dict = {}
    if scope in {"all", "open", "upcoming", "closed", "listed"}:
        statuses = ("open", "upcoming", "closed", "listed") if scope == "all" else (scope,)
        results["ipos"] = sync_upstox_ipos_by_status(db, statuses=statuses)
    if scope in {"all", "indianapi"}:
        results["indianapi"] = sync_indianapi_ipos(db)
    if scope in {"all", "market"}:
        results["market"] = sync_live_market_indices(db)
    if scope in {"all", "news"}:
        results["news"] = sync_licensed_financial_news(db)

    record_audit_event(db, action="admin_manual_sync", entity_type="sync", user_id=admin.id, details={"scope": scope})
    return results


@router.post("/import", response_model=IngestionSummaryOut)
async def admin_import_file(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> IngestionSummaryOut:
    """Import historical IPO dataset from CSV, Excel (.xlsx/.xls), or JSON."""
    raw = await file.read()
    summary = ingest_historical_file(db, raw, file.filename or "import.csv", actor_user_id=admin.id, auto_verify=False)
    return IngestionSummaryOut(**summary)


@router.post("/retrain")
def admin_retrain_models(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    from ml.train import train_and_export

    report = train_and_export()
    record_audit_event(db, action="admin_ml_retrain", entity_type="model_version", user_id=admin.id, details={"version": report.get("version_tag")})
    return {
        "retrained": True,
        "version_tag": report.get("version_tag"),
        "winning_model": report.get("stages", {}).get("after_close", {}).get("winning_model"),
    }


@router.post("/test-connection")
def admin_test_connection(
    provider: str = Query(default="gemini"),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    if provider == "gemini":
        return test_gemini_connection(db)
    if provider == "indianapi":
        return IndianAPIClient().test_connection(db)
    if provider == "upstox":
        res = UpstoxClient().test_connection(db)
        return {
            "provider": "upstox",
            "configured": res.status_code is not None or not res.token_expired,
            "connected": res.success,
            "status_code": res.status_code,
            "token_expired": res.token_expired,
            "error_type": "authentication_failed" if res.token_expired else ("api_error" if not res.success else None),
            "error": res.error,
        }
    if provider in {"nse", "bse"}:
        res = AuthorizedExchangeAdapter(provider, f"https://www.{provider}india.com").check_configured(db)
        return {"provider": provider, "configured": False, "connected": res.success, "error_type": "not_configured", "error": res.error}
    if provider == "news":
        res = sync_licensed_financial_news(db)
        return {"provider": "news", "configured": bool(res.get("synced")), "connected": bool(res.get("synced")), "error": res.get("error")}
    raise HTTPException(status_code=400, detail="Unknown provider.")


@router.get("/api-tests")
def admin_run_all_api_tests(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Run diagnostic connection tests across all configured backend API providers."""
    gemini_res = test_gemini_connection(db)
    indian_res = IndianAPIClient().test_connection(db)
    upstox_res = UpstoxClient().test_connection(db)
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "results": [
            gemini_res,
            indian_res,
            {
                "provider": "upstox",
                "configured": not (upstox_res.error and "not configured" in upstox_res.error.lower()),
                "connected": upstox_res.success,
                "status_code": upstox_res.status_code,
                "token_expired": upstox_res.token_expired,
                "error_type": "authentication_failed" if upstox_res.token_expired else ("api_error" if not upstox_res.success else None),
                "error": upstox_res.error,
            },
        ],
    }


@router.post("/retry-job/{job_name}")
def admin_retry_job(job_name: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        res = run_job_now(job_name)
        record_audit_event(db, action="admin_retry_job", entity_type="scheduled_job", entity_id=job_name, user_id=admin.id)
        return {"job_name": job_name, "result": res}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/reprocess-document/{document_id}")
def admin_reprocess_document(document_id: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    doc = db.query(ProspectusDocument).filter(ProspectusDocument.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Prospectus document not found.")
    pages, _ocr = extract_pages_from_file(Path(doc.file_path))
    ext = extract_and_cross_validate_document(db, doc, pages)
    db.commit()
    return {
        "document_id": doc.id,
        "extraction_id": ext.id if ext else None,
        "cross_validation_passed": ext.cross_validation_passed if ext else False,
        "ambiguity_flags": ext.ambiguity_flags if ext else [],
    }


@router.post("/run-forecast/{slug}")
def admin_run_automated_forecast(
    slug: str,
    forecast_stage: str = Query(default="after_close"),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    ipo = db.query(IPO).filter((IPO.slug == slug) | (IPO.id == slug)).first()
    if not ipo:
        raise HTTPException(status_code=404, detail="IPO not found.")
    pred = run_automated_forecast_pipeline(db, ipo, forecast_stage=forecast_stage)
    if not pred:
        return {"generated": False, "message": "Insufficient historical evidence or model unavailable."}
    return {"generated": True, "prediction_id": pred.id, "prob_positive": pred.prob_positive, "forecast_stage": pred.forecast_stage}
