from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

# Standard Indian exchange public holidays (configurable/extendable per exchange circular)
INDIAN_EXCHANGE_HOLIDAYS: set[date] = {
    date(2026, 1, 26),   # Republic Day
    date(2026, 3, 3),    # Holi
    date(2026, 3, 26),   # Ram Navami
    date(2026, 3, 31),   # Mahavir Jayanti
    date(2026, 4, 3),    # Good Friday
    date(2026, 4, 14),   # Dr. Ambedkar Jayanti
    date(2026, 5, 1),    # Maharashtra Day
    date(2026, 8, 15),   # Independence Day
    date(2026, 10, 2),   # Gandhi Jayanti
    date(2026, 10, 20),  # Dussehra
    date(2026, 11, 9),   # Diwali Balipratipada
    date(2026, 11, 24),  # Guru Nanak Jayanti
    date(2026, 12, 25),  # Christmas
}


class IndianMarketCalendar:
    """Asia/Kolkata trading day, market hours, and IPO bidding window helper."""

    @staticmethod
    def now_ist() -> datetime:
        return datetime.now(IST)

    @staticmethod
    def is_trading_day(dt: Optional[datetime] = None) -> bool:
        d = (dt or IndianMarketCalendar.now_ist()).astimezone(IST).date()
        if d.weekday() >= 5:  # Saturday=5, Sunday=6
            return False
        return d not in INDIAN_EXCHANGE_HOLIDAYS

    @staticmethod
    def is_equity_market_hours(dt: Optional[datetime] = None) -> bool:
        cur = (dt or IndianMarketCalendar.now_ist()).astimezone(IST)
        if not IndianMarketCalendar.is_trading_day(cur):
            return False
        t = cur.time()
        return time(9, 15) <= t <= time(15, 35)

    @staticmethod
    def is_ipo_bidding_hours(dt: Optional[datetime] = None) -> bool:
        cur = (dt or IndianMarketCalendar.now_ist()).astimezone(IST)
        if not IndianMarketCalendar.is_trading_day(cur):
            return False
        t = cur.time()
        return time(10, 0) <= t <= time(17, 15)

    @staticmethod
    def next_upstox_expiry_ist(issued_at: Optional[datetime] = None) -> datetime:
        """Upstox standard OAuth tokens expire daily at 03:30 AM IST the following morning."""
        ref = (issued_at or IndianMarketCalendar.now_ist()).astimezone(IST)
        target_date = ref.date() if ref.time() < time(3, 30) else (ref.date() + timedelta(days=1))
        return datetime.combine(target_date, time(3, 30), tzinfo=IST).astimezone(timezone.utc)


@dataclass
class UsagePermissions:
    internal_research: bool = True
    historical_storage: bool = True
    ml_training: bool = True
    public_display: bool = True
    commercial_redistribution: bool = False

    def to_dict(self) -> Dict[str, bool]:
        return {
            "internal_research": self.internal_research,
            "historical_storage": self.historical_storage,
            "ml_training": self.ml_training,
            "public_display": self.public_display,
            "commercial_redistribution": self.commercial_redistribution,
        }


@dataclass
class ProviderResult:
    success: bool
    provider: str
    data: Any = None
    error: Optional[str] = None
    status_code: Optional[int] = None
    token_expired: bool = False
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source_url: Optional[str] = None
    permissions: UsagePermissions = field(default_factory=UsagePermissions)


class BaseIPODataProvider:
    name: str = "base"

    def test_connection(self, db: Any) -> ProviderResult:
        raise NotImplementedError

    def fetch_ipos(self, db: Any, status: str = "open", issue_type: Optional[str] = None) -> ProviderResult:
        raise NotImplementedError

    def fetch_ipo_details(self, db: Any, external_id: str) -> ProviderResult:
        raise NotImplementedError
