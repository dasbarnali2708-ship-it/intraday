"""Schemas for the Market Direction Confirmation Engine (Section 4) and Pre-Market Briefing (Section 15)."""

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.market_data.schemas import DataStatus

MarketBiasLabel = Literal[
    "STRONG BULLISH",
    "BULLISH",
    "NEUTRAL",
    "BEARISH",
    "STRONG BEARISH",
    "INSUFFICIENT DATA",
]

DirectionFactorId = Literal[
    "global_markets",
    "asian_markets",
    "india_vix",
    "gift_nifty",
    "nifty_50",
    "sensex",
    "market_breadth",
    "intraday_price_action",
    "smc_structure",
]


class DirectionFactorConfig(BaseModel):
    """Configurable ON/OFF control and raw weight for a single direction factor."""

    factor_id: DirectionFactorId
    order: int
    label: str
    enabled: bool = True
    weight: float = Field(ge=0.0, le=100.0)
    description: str = ""


class DirectionEngineConfig(BaseModel):
    """Persisted configuration for all 9 market direction confirmation factors."""

    factors: List[DirectionFactorConfig]
    min_active_weight_pct: float = Field(default=25.0, ge=5.0, le=100.0)


class DirectionConfigUpdateRequest(BaseModel):
    """Update payload for factor ON/OFF toggles and weights."""

    factors: List[DirectionFactorConfig]
    min_active_weight_pct: Optional[float] = Field(default=None, ge=5.0, le=100.0)


class FactorEvaluation(BaseModel):
    """Transparent per-factor calculation, contribution, and data-quality status."""

    factor_id: DirectionFactorId
    order: int
    label: str
    enabled: bool
    raw_weight: float
    normalized_weight_pct: float
    effective_weight_pct: float
    # Directional score on -1.0 (max bearish) to +1.0 (max bullish); None when unavailable/disabled
    directional_signal: Optional[float] = None
    # Factor strength on 0..100 scale (50 = neutral)
    factor_score: Optional[float] = None
    # Weighted contribution to the 0..100 total score
    weighted_contribution: float = 0.0
    stance: Literal["BULLISH", "BEARISH", "NEUTRAL", "DISABLED", "UNAVAILABLE"] = "UNAVAILABLE"
    data_status: DataStatus = DataStatus.DATA_UNAVAILABLE
    reason: str


class MarketDirectionReport(BaseModel):
    """Complete, transparent 0-100 Market Direction Confirmation output."""

    score: Optional[float] = None  # 0..100 when sufficient data; None when insufficient
    bias: MarketBiasLabel
    is_probability: bool = False
    disclaimer: str = (
        "This score is a transparent weighted confirmation metric (0-100), NOT a statistical probability. "
        "It reflects broad market context only and never serves as an individual stock BUY/SELL signal."
    )
    active_weight_coverage_pct: float
    enabled_factor_count: int
    available_factor_count: int
    factors: List[FactorEvaluation]
    conflicting_signals: List[str] = Field(default_factory=list)
    missing_data_warnings: List[str] = Field(default_factory=list)
    delayed_data_warnings: List[str] = Field(default_factory=list)
    calculation_explanation: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PreMarketBriefing(BaseModel):
    """Pre-market opening indication separate from confirmed intraday bias (Section 15)."""

    expected_opening: Literal["POSSIBLE_GAP_UP", "POSSIBLE_GAP_DOWN", "FLAT_OPENING", "UNAVAILABLE"]
    expected_bias: MarketBiasLabel
    gift_nifty_gap_points: Optional[float] = None
    gift_nifty_gap_percent: Optional[float] = None
    nifty_previous_close: Optional[float] = None
    sensex_previous_close: Optional[float] = None
    india_vix_value: Optional[float] = None
    global_summary: Dict[str, Optional[float]] = Field(default_factory=dict)
    separation_note: str = (
        "Expected pre-market opening direction is an indicative offshore/global cue and remains strictly "
        "separate from confirmed NSE/BSE intraday price-action direction after 09:15 IST."
    )
    missing_warnings: List[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
