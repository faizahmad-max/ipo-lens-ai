from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import APILog, DataSource, FinancialNews, IPO, NewsSentiment

# Financial-domain lexicon fallback when FinBERT weights are not loaded locally
POSITIVE_FIN_WORDS = {
    "oversubscribed", "subscribed", "surge", "strong", "growth", "profit", "expansion",
    "anchor", "institutional", "qib", "approved", "record", "rally", "upgrade", "profitability",
    "gain", "demand", "healthy", "robust", "orderbook",
}
NEGATIVE_FIN_WORDS = {
    "loss", "slump", "decline", "weak", "muted", "debt", "litigation", "penalty", "fraud",
    "default", "delay", "risk", "downgrade", "cut", "warning", "investigation", "probe",
    "slowdown", "volatility", "discount", "concern",
}


def classify_financial_sentiment(text: str) -> Tuple[str, float, float, str]:
    """Classify financial text into Positive / Negative / Neutral with score & confidence.

    Uses FinBERT (`ProsusAI/finbert`) via `transformers` if installed and cached,
    otherwise uses a deterministic financial-domain lexicon analyzer.
    """
    try:
        from transformers import pipeline  # type: ignore

        clf = pipeline("sentiment-analysis", model="ProsusAI/finbert", local_files_only=True)
        out = clf(text[:512])[0]
        raw_label = str(out["label"]).lower()
        conf = float(out["score"])
        if "pos" in raw_label:
            return "Positive", round(conf, 3), round(conf, 3), "ProsusAI/finbert"
        if "neg" in raw_label:
            return "Negative", round(-conf, 3), round(conf, 3), "ProsusAI/finbert"
        return "Neutral", 0.0, round(conf, 3), "ProsusAI/finbert"
    except Exception:
        tokens = [t.strip(".,!?:;()[]{}\"'").lower() for t in text.split()]
        pos_hits = sum(1 for t in tokens if t in POSITIVE_FIN_WORDS)
        neg_hits = sum(1 for t in tokens if t in NEGATIVE_FIN_WORDS)
        total_hits = pos_hits + neg_hits
        if total_hits == 0:
            return "Neutral", 0.0, 0.55, "financial_lexicon_v1"
        raw_score = (pos_hits - neg_hits) / total_hits
        conf = round(min(0.95, 0.55 + 0.08 * total_hits), 3)
        if raw_score >= 0.2:
            return "Positive", round(raw_score, 3), conf, "financial_lexicon_v1"
        if raw_score <= -0.2:
            return "Negative", round(raw_score, 3), conf, "financial_lexicon_v1"
        return "Neutral", round(raw_score, 3), conf, "financial_lexicon_v1"


def compute_article_hash(headline: str, source_url: Optional[str] = None) -> str:
    norm = f"{headline.strip().lower()}|{(source_url or '').strip().lower()}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def ingest_news_articles(
    db: Session,
    articles: List[Dict[str, Any]],
    provider_name: str = "licensed_news_api",
) -> Dict[str, int]:
    """Deduplicate, classify sentiment, and persist financial news records."""
    now = datetime.now(timezone.utc)
    inserted = 0
    duplicates_skipped = 0
    seen_hashes: set[str] = set()

    all_ipos = db.query(IPO).all()
    for art in articles:
        headline = str(art.get("headline") or art.get("title") or "").strip()
        if not headline:
            continue
        url = art.get("url") or art.get("source_url")
        c_hash = compute_article_hash(headline, url)

        if c_hash in seen_hashes or db.query(FinancialNews).filter(FinancialNews.content_hash == c_hash).first():
            duplicates_skipped += 1
            continue
        seen_hashes.add(c_hash)

        summary = str(art.get("summary") or art.get("description") or "").strip() or None
        full_txt = f"{headline}. {summary or ''}"
        label, score, conf, model_name = classify_financial_sentiment(full_txt)

        matched_ipo: Optional[IPO] = None
        rel_co = art.get("related_company")
        for ipo in all_ipos:
            if ipo.company and (
                ipo.company.name.lower() in full_txt.lower()
                or (rel_co and rel_co.lower() in ipo.company.name.lower())
            ):
                matched_ipo = ipo
                break

        pub_raw = art.get("published_at") or art.get("publishedAt")
        try:
            pub_dt = datetime.fromisoformat(str(pub_raw).replace("Z", "+00:00")) if pub_raw else now
        except ValueError:
            pub_dt = now

        db.add(
            FinancialNews(
                ipo_id=matched_ipo.id if matched_ipo else None,
                content_hash=c_hash,
                related_company=matched_ipo.company.name if matched_ipo and matched_ipo.company else rel_co,
                sector=art.get("sector") or (matched_ipo.company.sector if matched_ipo and matched_ipo.company else None),
                category=art.get("category") or ("open_ipo" if matched_ipo else "market_news"),
                headline=headline[:510],
                summary=summary,
                article_url=url,
                sentiment_label=label,
                sentiment_score=score,
                sentiment_confidence=conf,
                nlp_model=model_name,
                source=art.get("source") or provider_name,
                source_url=url,
                observation_timestamp=pub_dt,
                publication_timestamp=pub_dt,
                retrieval_timestamp=now,
                units="SENTIMENT_SCORE",
                data_quality_status="verified",
                is_verified=True,
            )
        )
        # Also mirror into news_sentiment for existing sentiment consumers if not duplicated
        if not db.query(NewsSentiment).filter(NewsSentiment.headline == headline[:510]).first():
            db.add(
                NewsSentiment(
                    ipo_id=matched_ipo.id if matched_ipo else None,
                    sector=art.get("sector") or (matched_ipo.company.sector if matched_ipo and matched_ipo.company else None),
                    category=art.get("category") or "ipo_news",
                    headline=headline[:510],
                    summary=summary,
                    source_url=url,
                    sentiment_score=score,
                    sentiment_scope="company" if matched_ipo else "macro",
                    source=art.get("source") or provider_name,
                    observation_timestamp=pub_dt,
                    publication_timestamp=pub_dt,
                    retrieval_timestamp=now,
                    units="SENTIMENT_SCORE",
                    data_quality_status="verified",
                    is_verified=True,
                )
            )
        inserted += 1

    db.commit()
    return {"inserted": inserted, "duplicates_skipped": duplicates_skipped}


def sync_licensed_financial_news(db: Session) -> Dict[str, Any]:
    """Fetch Indian IPO & equity market news from configured licensed News API (`NEWS_API_KEY`)."""
    settings = get_settings()
    if not settings.NEWS_API_KEY:
        return {"synced": False, "error": "NEWS_API_KEY not configured.", "inserted": 0}

    url = "https://newsapi.org/v2/everything"
    params = {
        "q": "Indian IPO OR SEBI DRHP OR NSE SME OR BSE IPO",
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": 25,
        "apiKey": settings.NEWS_API_KEY,
    }
    t0 = time.monotonic()
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(url, params=params)
        latency = round((time.monotonic() - t0) * 1000.0, 2)
        db.add(
            APILog(
                provider="news_api",
                endpoint="/v2/everything",
                method="GET",
                status_code=resp.status_code,
                success=resp.is_success,
                latency_ms=latency,
                error_message=None if resp.is_success else resp.text[:300],
            )
        )
        ds = db.query(DataSource).filter(DataSource.source_type == "news").first()
        if ds:
            ds.last_sync_at = datetime.now(timezone.utc)
            ds.last_status = "connected" if resp.is_success else "error"
        db.commit()

        if not resp.is_success:
            return {"synced": False, "error": f"News API HTTP {resp.status_code}", "inserted": 0}

        raw_articles = (resp.json() or {}).get("articles") or []
        formatted = [
            {
                "headline": a.get("title"),
                "summary": a.get("description"),
                "url": a.get("url"),
                "source": (a.get("source") or {}).get("name") or "NewsAPI",
                "published_at": a.get("publishedAt"),
            }
            for a in raw_articles
        ]
        res = ingest_news_articles(db, formatted, provider_name="news_api")
        return {"synced": True, **res}
    except httpx.RequestError as exc:
        return {"synced": False, "error": str(exc), "inserted": 0}
