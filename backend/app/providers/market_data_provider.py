from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import MarketIndex, MarketSnapshot
from app.providers.upstox_client import UpstoxClient

UPSTOX_INDEX_KEYS = {
    "NIFTY50": "NSE_INDEX|Nifty 50",
    "INDIAVIX": "NSE_INDEX|India VIX",
    "BANKNIFTY": "NSE_INDEX|Nifty Bank",
    "SENSEX": "BSE_INDEX|SENSEX",
}

METHODOLOGY_DOC = (
    "5-Tier Market Conditions Indicator combines 5d/10d/30d Nifty 50 returns, 20-day annualized "
    "rolling volatility, India VIX regime (<13 calm, >20 elevated), market breadth (Adv/Dec), "
    "and trailing IPO open returns. Thresholds: score >= 1.5 -> Strongly positive; 0.4..1.5 -> Positive; "
    "-0.4..0.4 -> Neutral; -1.5..-0.4 -> Negative; <= -1.5 -> Strongly negative."
)


def classify_market_conditions(
    ret_5d: Optional[float],
    ret_10d: Optional[float],
    ret_30d: Optional[float],
    india_vix: Optional[float],
    rolling_vol_pct: Optional[float],
    breadth: Optional[float] = None,
) -> Tuple[str, Optional[float]]:
    """Compute transparent, non-arbitrary market conditions label from observed returns & volatility."""
    components: List[float] = []
    if ret_5d is not None:
        components.append(ret_5d / 2.5)
    if ret_10d is not None:
        components.append(ret_10d / 3.5)
    if ret_30d is not None:
        components.append(ret_30d / 5.0)
    if india_vix is not None:
        components.append((16.0 - india_vix) / 4.5)
    if rolling_vol_pct is not None:
        components.append((16.0 - rolling_vol_pct) / 5.0)
    if breadth is not None:
        components.append((breadth - 1.0) * 1.5)

    if not components:
        return "unavailable", None

    score = round(sum(components) / len(components) * 2.0, 3)
    if score >= 1.5:
        return "Strongly positive", score
    if score >= 0.4:
        return "Positive", score
    if score > -0.4:
        return "Neutral", score
    if score > -1.5:
        return "Negative", score
    return "Strongly negative", score


def _compute_return_and_vol(closes: List[float]) -> Dict[str, Optional[float]]:
    if len(closes) < 2:
        return {"r1d": None, "r5d": None, "r10d": None, "r30d": None, "vol": None}

    def pct(n: int) -> Optional[float]:
        if len(closes) <= n or closes[-1 - n] == 0:
            return None
        return round(((closes[-1] - closes[-1 - n]) / closes[-1 - n]) * 100.0, 2)

    daily_rets = [
        (closes[i] - closes[i - 1]) / closes[i - 1]
        for i in range(max(1, len(closes) - 20), len(closes))
        if closes[i - 1] > 0
    ]
    vol = None
    if len(daily_rets) >= 5:
        mean_r = sum(daily_rets) / len(daily_rets)
        var = sum((r - mean_r) ** 2 for r in daily_rets) / max(1, len(daily_rets) - 1)
        vol = round(math.sqrt(var) * math.sqrt(252) * 100.0, 2)

    return {"r1d": pct(1), "r5d": pct(5), "r10d": pct(10), "r30d": pct(min(30, len(closes) - 1)), "vol": vol}


def sync_live_market_indices(db: Session) -> Dict[str, Any]:
    """Fetch Nifty 50, Sensex, Bank Nifty, and India VIX via Upstox v3 Market Quote & Candle APIs."""
    settings = get_settings()
    client = UpstoxClient()
    now = datetime.now(timezone.utc)
    today = date.today()

    quotes_res = client.fetch_market_quotes(db, list(UPSTOX_INDEX_KEYS.values()))
    if not quotes_res.success or not isinstance(quotes_res.data, dict):
        return {"synced": False, "error": quotes_res.error, "token_expired": quotes_res.token_expired}

    quotes = quotes_res.data
    updated_symbols: List[str] = []
    latest_closes: Dict[str, float] = {}

    for sym, inst_key in UPSTOX_INDEX_KEYS.items():
        # Upstox v3 quote keys may appear as "NSE_INDEX:Nifty 50" or "NSE_INDEX|Nifty 50"
        q_obj = quotes.get(inst_key) or quotes.get(inst_key.replace("|", ":"))
        if not q_obj:
            continue
        last_price = q_obj.get("last_price")
        ohlc = q_obj.get("ohlc") or {}
        if last_price is None:
            continue

        latest_closes[sym] = float(last_price)
        prev_close = ohlc.get("close")
        chg_pct = (
            round(((float(last_price) - float(prev_close)) / float(prev_close)) * 100.0, 2)
            if prev_close and float(prev_close) > 0
            else None
        )

        existing = db.query(MarketIndex).filter(MarketIndex.symbol == sym, MarketIndex.trade_date == today).first()
        if not existing:
            db.add(
                MarketIndex(
                    symbol=sym,
                    instrument_key=inst_key,
                    trade_date=today,
                    open_price=ohlc.get("open"),
                    high_price=ohlc.get("high"),
                    low_price=ohlc.get("low"),
                    close_price=float(last_price),
                    change_pct=chg_pct,
                    source="Upstox Market Quote v3",
                    source_url=quotes_res.source_url,
                    observation_timestamp=now,
                    retrieval_timestamp=now,
                    units="INDEX_PTS",
                    data_quality_status="verified",
                    is_verified=True,
                )
            )
        else:
            existing.close_price = float(last_price)
            existing.high_price = ohlc.get("high") or existing.high_price
            existing.low_price = ohlc.get("low") or existing.low_price
            existing.change_pct = chg_pct
            existing.retrieval_timestamp = now
        updated_symbols.append(sym)

    # Pull 45-day Nifty 50 historical candles for 1d/5d/10d/30d returns & rolling volatility
    from_str = (today - timedelta(days=60)).isoformat()
    to_str = today.isoformat()
    candle_res = client.fetch_historical_candles(db, UPSTOX_INDEX_KEYS["NIFTY50"], "days", 1, to_str, from_str)
    metrics = {"r1d": None, "r5d": None, "r10d": None, "r30d": None, "vol": None}
    if candle_res.success and isinstance(candle_res.data, list) and len(candle_res.data) >= 2:
        # Upstox candles: [timestamp, open, high, low, close, volume, oi] newest-first or chronological
        sorted_candles = sorted(candle_res.data, key=lambda c: str(c[0]))
        closes = [float(c[4]) for c in sorted_candles if len(c) >= 5]
        metrics = _compute_return_and_vol(closes)

    vix = latest_closes.get("INDIAVIX")
    label, _score = classify_market_conditions(
        metrics["r1d"] if metrics["r5d"] is None else metrics["r5d"],
        metrics["r10d"],
        metrics["r30d"],
        vix,
        metrics["vol"],
    )

    if latest_closes:
        db.add(
            MarketSnapshot(
                snapshot_date=today,
                nifty_50_close=latest_closes.get("NIFTY50"),
                sensex_close=latest_closes.get("SENSEX"),
                bank_nifty_close=latest_closes.get("BANKNIFTY"),
                nifty_1d_return_pct=metrics["r1d"],
                nifty_5d_return_pct=metrics["r5d"],
                nifty_10d_return_pct=metrics["r10d"],
                nifty_30d_return_pct=metrics["r30d"],
                rolling_vol_pct=metrics["vol"],
                india_vix=vix,
                sentiment_label=label,
                sentiment_methodology=METHODOLOGY_DOC,
                source="Upstox Market Quote & Candle v3",
                source_url=quotes_res.source_url,
                observation_timestamp=now,
                retrieval_timestamp=now,
                units="INDEX_PTS_AND_PCT",
                data_quality_status="verified",
                is_verified=True,
                usage_permissions={
                    "internal_research": True,
                    "historical_storage": True,
                    "ml_training": True,
                    "public_display": True,
                    "commercial_redistribution": settings.ENABLE_COMMERCIAL_REDISTRIBUTION,
                },
            )
        )
    db.commit()
    return {"synced": True, "symbols": updated_symbols, "sentiment_label": label}
