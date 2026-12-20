from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from app.core.config import get_settings


@dataclass
class ComplianceState:
    """Mutable runtime compliance feature flags (persisted/overridden via DB or admin)."""

    private_research_mode: bool = True
    public_forecasting_enabled: bool = False
    paid_research_enabled: bool = False
    allow_gmp_features: bool = False
    commercial_redistribution_enabled: bool = False
    demo_mode: bool = True

    def to_dict(self) -> Dict[str, bool]:
        return {
            "private_research_mode": self.private_research_mode,
            "public_forecasting_enabled": self.public_forecasting_enabled,
            "paid_research_enabled": self.paid_research_enabled,
            "allow_gmp_features": self.allow_gmp_features,
            "commercial_redistribution_enabled": self.commercial_redistribution_enabled,
            "demo_mode": self.demo_mode,
        }


def init_compliance_state() -> ComplianceState:
    settings = get_settings()
    return ComplianceState(
        private_research_mode=settings.PRIVATE_RESEARCH_MODE,
        public_forecasting_enabled=settings.effective_public_forecasting,
        paid_research_enabled=settings.PAID_RESEARCH_ENABLED,
        allow_gmp_features=False,  # GMP permanently disabled in default production policy
        commercial_redistribution_enabled=settings.ENABLE_COMMERCIAL_REDISTRIBUTION,
        demo_mode=not settings.is_live_mode and settings.DEMO_MODE,
    )


COMPLIANCE_STATE = init_compliance_state()

NON_ADVISORY_NOTICE = (
    "IPO Lens AI provides statistical and machine-learning research tools for educational "
    "and analytical purposes only. It is NOT a SEBI-registered investment advisor or research "
    "analyst. Outputs never guarantee investment returns and do not constitute buy, sell, "
    "apply, or avoid recommendations."
)
