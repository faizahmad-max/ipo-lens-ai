from __future__ import annotations

from typing import Dict, List, Set

FORECAST_STAGES: List[str] = [
    "before_open",
    "day_1_eod",
    "day_2_eod",
    "before_deadline",
    "after_close",
    "before_listing",
]

STAGE_SUBSCRIPTION_ACCESS: Dict[str, Set[str]] = {
    "before_open": set(),
    "day_1_eod": {"day_1"},
    "day_2_eod": {"day_1", "day_2"},
    "before_deadline": {"day_1", "day_2", "before_deadline"},
    "after_close": {"day_1", "day_2", "before_deadline", "final"},
    "before_listing": {"day_1", "day_2", "before_deadline", "final"},
}

PROHIBITED_FEATURE_SUBSTRINGS: tuple[str, ...] = ("gmp", "grey_market", "listing_open", "listing_close")

RETURN_DISTRIBUTION_BINS: List[Dict[str, object]] = [
    {"label": "Loss > 10%", "min_pct": None, "max_pct": -10.0},
    {"label": "Loss 5% to 10%", "min_pct": -10.0, "max_pct": -5.0},
    {"label": "Loss 0% to 5%", "min_pct": -5.0, "max_pct": -0.05},
    {"label": "Flat (0%)", "min_pct": -0.05, "max_pct": 0.05},
    {"label": "Gain 0% to 5%", "min_pct": 0.05, "max_pct": 5.0},
    {"label": "Gain 5% to 10%", "min_pct": 5.0, "max_pct": 10.0},
    {"label": "Gain 10% to 20%", "min_pct": 10.0, "max_pct": 20.0},
    {"label": "Gain > 20%", "min_pct": 20.0, "max_pct": None},
]

FEATURE_HUMAN_NAMES: Dict[str, tuple[str, str, str]] = {
    # feature: (display_name, positive_hinglish, negative_hinglish)
    "log_qib_x": (
        "Institutional (QIB) Demand",
        "QIB institutional demand strong hai, jo historical positive listing se correlated raha hai.",
        "QIB institutional participation kamzor hai.",
    ),
    "log_nii_x": (
        "NII / HNI Participation",
        "NII/HNI subscription interest achha hai.",
        "NII/HNI demand muted dikh rahi hai.",
    ),
    "log_retail_x": (
        "Retail Investor Demand",
        "Retail category subscription healthy hai.",
        "Retail demand abhi slow hai.",
    ),
    "qib_momentum_x": (
        "Institutional Demand Momentum",
        "QIB demand mein Day-on-Day tezi aayi hai.",
        "QIB demand momentum kamzor hai.",
    ),
    "revenue_cagr_3y_pct": (
        "3-Year Revenue CAGR",
        "Consistent revenue growth strong fundamental track record dikhata hai.",
        "Revenue growth rate peer average se kam hai.",
    ),
    "pat_growth_pct": (
        "Profit After Tax (PAT) Growth",
        "Profitability growth mazboot hai.",
        "PAT growth slow ya negative hai.",
    ),
    "ebitda_margin_pct": (
        "EBITDA Margin",
        "Operating EBITDA margin healthy hai.",
        "EBITDA margin par pressure hai.",
    ),
    "debt_to_equity": (
        "Debt-to-Equity Leverage",
        "Balance sheet par debt kam hai.",
        "High debt-to-equity balance sheet risk badhata hai.",
    ),
    "roe_pct": (
        "Return on Equity (ROE)",
        "Capital efficiency (ROE) achhi hai.",
        "Return on Equity kamzor hai.",
    ),
    "roce_pct": (
        "Return on Capital Employed (ROCE)",
        "ROCE strong capital returns dikhata hai.",
        "ROCE peer benchmark se neeche hai.",
    ),
    "ocf_to_pat_ratio": (
        "Operating Cash Flow / PAT",
        "Profits operating cash flow mein convert ho rahe hain.",
        "Weak operating cash flow conversion earnings quality risk dikhata hai.",
    ),
    "relative_pe_discount": (
        "Relative Valuation vs Peers",
        "Peers ke mukable valuation reasonable ya discount par hai.",
        "Peers ke mukable IPO valuation mehnga (premium) lag raha hai.",
    ),
    "is_loss_making": (
        "Loss-Making Issuer Indicator",
        "Company profitable hai.",
        "Company abhi loss-making hai, jisse valuation uncertainty badhti hai.",
    ),
    "nifty_30d_return_pct": (
        "30-Day Nifty 50 Trend",
        "Broad market (Nifty 50) 30-day trend supportive hai.",
        "Broad market weakness listing sentiment par pressure daal sakti hai.",
    ),
    "india_vix": (
        "India VIX Volatility",
        "Market volatility (India VIX) calm range mein hai.",
        "Elevated India VIX market uncertainty aur risk badhata hai.",
    ),
    "recent_ipo_avg_gain_pct": (
        "Recent IPO Listing Regime",
        "Recent IPO listings ka average sentiment positive raha hai.",
        "Recent IPOs ka listing track record weak raha hai.",
    ),
    "ofs_pct": (
        "Offer for Sale (OFS) Share",
        "Issue ka bada hissa fresh growth capital hai.",
        "High Offer for Sale (promoter/investor exit) sentiment par asar daal sakta hai.",
    ),
    "rhp_risk_score": (
        "RHP Document Risk Index",
        "Prospectus mein flagged risk severity low-to-moderate hai.",
        "RHP mein high financial/litigation risk indicators mile hain.",
    ),
    "news_sentiment_score": (
        "Financial News Sentiment",
        "Company-specific financial news coverage positive hai.",
        "Media/news sentiment cautious ya negative hai.",
    ),
}
