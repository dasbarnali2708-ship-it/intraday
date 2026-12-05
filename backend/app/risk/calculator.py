"""Position sizing, risk limits, and configurable NSE/BSE intraday charge calculator (Section 16)."""

import math
from typing import List, Literal, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import UserSetting

CHARGE_SCHEDULE_KEY = "nse_bse_charge_schedule"
RISK_LIMITS_KEY = "risk_limits_config"


class ChargeSchedule(BaseModel):
    """Configurable NSE/BSE intraday equity brokerage & statutory charge rates."""

    brokerage_pct: float = Field(default=0.0003, ge=0.0, le=0.05)         # 0.03%
    max_brokerage_per_order: float = Field(default=20.0, ge=0.0)         # Rs 20 cap per side
    stt_sell_pct: float = Field(default=0.00025, ge=0.0, le=0.01)        # 0.025% on sell side intraday
    nse_txn_pct: float = Field(default=0.0000297, ge=0.0, le=0.01)       # 0.00297%
    bse_txn_pct: float = Field(default=0.0000375, ge=0.0, le=0.01)       # 0.00375%
    sebi_fee_pct: float = Field(default=0.000001, ge=0.0, le=0.001)      # Rs 10/crore = 0.0001%
    stamp_duty_buy_pct: float = Field(default=0.00003, ge=0.0, le=0.01)  # 0.003% on buy side
    ipft_nse_pct: float = Field(default=0.000001, ge=0.0, le=0.001)      # 0.0001% NSE IPFT
    gst_pct: float = Field(default=0.18, ge=0.0, le=0.5)                 # 18% GST on brokerage + txn + sebi + ipft


class RiskLimitsConfig(BaseModel):
    """Configurable daily and per-trade risk limits."""

    default_capital: float = Field(default=100000.0, gt=0.0)
    max_risk_per_trade_pct: float = Field(default=2.0, gt=0.0, le=20.0)
    max_daily_loss_pct: float = Field(default=5.0, gt=0.0, le=50.0)
    max_open_positions: int = Field(default=5, ge=1, le=50)
    default_slippage_bps: float = Field(default=2.0, ge=0.0, le=100.0)


class ChargeBreakdown(BaseModel):
    brokerage: float
    stt: float
    exchange_txn: float
    sebi_fee: float
    stamp_duty: float
    ipft: float
    gst: float
    total_charges: float


class RiskCalculationRequest(BaseModel):
    capital: float = Field(gt=0.0)
    risk_percent: float = Field(gt=0.0, le=50.0)
    entry_price: float = Field(gt=0.0)
    stop_loss: float = Field(gt=0.0)
    target: float = Field(gt=0.0)
    quantity: Optional[int] = Field(default=None, gt=0)
    exchange: Literal["NSE", "BSE"] = "NSE"
    side: Literal["BUY", "SELL"] = "BUY"


class RiskCalculationResult(BaseModel):
    side: Literal["BUY", "SELL"]
    exchange: Literal["NSE", "BSE"]
    capital: float
    risk_percent: float
    max_risk_amount: float
    recommended_quantity: int
    effective_quantity: int
    position_value: float
    risk_per_unit: float
    reward_per_unit: float
    gross_potential_loss: float
    gross_potential_profit: float
    charges_at_target: ChargeBreakdown
    charges_at_stop: ChargeBreakdown
    net_potential_loss: float
    net_potential_profit: float
    risk_reward_gross: float
    risk_reward_net: float
    breakeven_points: float
    warnings: List[str] = Field(default_factory=list)


def load_charge_schedule(db: Session) -> ChargeSchedule:
    row = db.get(UserSetting, CHARGE_SCHEDULE_KEY)
    if not row or not row.value_json:
        return ChargeSchedule()
    try:
        return ChargeSchedule(**row.value_json)
    except Exception:
        return ChargeSchedule()


def save_charge_schedule(db: Session, schedule: ChargeSchedule) -> ChargeSchedule:
    row = db.get(UserSetting, CHARGE_SCHEDULE_KEY)
    if row is None:
        db.add(UserSetting(key=CHARGE_SCHEDULE_KEY, value_json=schedule.model_dump(mode="json")))
    else:
        row.value_json = schedule.model_dump(mode="json")
    db.commit()
    return schedule


def load_risk_limits(db: Session) -> RiskLimitsConfig:
    row = db.get(UserSetting, RISK_LIMITS_KEY)
    if not row or not row.value_json:
        return RiskLimitsConfig()
    try:
        return RiskLimitsConfig(**row.value_json)
    except Exception:
        return RiskLimitsConfig()


def save_risk_limits(db: Session, limits: RiskLimitsConfig) -> RiskLimitsConfig:
    row = db.get(UserSetting, RISK_LIMITS_KEY)
    if row is None:
        db.add(UserSetting(key=RISK_LIMITS_KEY, value_json=limits.model_dump(mode="json")))
    else:
        row.value_json = limits.model_dump(mode="json")
    db.commit()
    return limits


def calculate_roundtrip_charges(
    buy_price: float,
    sell_price: float,
    quantity: int,
    exchange: Literal["NSE", "BSE"],
    schedule: ChargeSchedule,
) -> ChargeBreakdown:
    """Compute realistic roundtrip NSE/BSE equity intraday charges."""
    buy_val = buy_price * quantity
    sell_val = sell_price * quantity
    turnover = buy_val + sell_val

    brok_buy = min(buy_val * schedule.brokerage_pct, schedule.max_brokerage_per_order)
    brok_sell = min(sell_val * schedule.brokerage_pct, schedule.max_brokerage_per_order)
    brokerage = round(brok_buy + brok_sell, 2)

    stt = round(sell_val * schedule.stt_sell_pct, 2)
    txn_rate = schedule.nse_txn_pct if exchange == "NSE" else schedule.bse_txn_pct
    exchange_txn = round(turnover * txn_rate, 2)
    sebi_fee = round(turnover * schedule.sebi_fee_pct, 2)
    stamp_duty = round(buy_val * schedule.stamp_duty_buy_pct, 2)
    ipft = round(turnover * schedule.ipft_nse_pct, 2) if exchange == "NSE" else 0.0

    taxable_base = brokerage + exchange_txn + sebi_fee + ipft
    gst = round(taxable_base * schedule.gst_pct, 2)
    total = round(brokerage + stt + exchange_txn + sebi_fee + stamp_duty + ipft + gst, 2)

    return ChargeBreakdown(
        brokerage=brokerage,
        stt=stt,
        exchange_txn=exchange_txn,
        sebi_fee=sebi_fee,
        stamp_duty=stamp_duty,
        ipft=ipft,
        gst=gst,
        total_charges=total,
    )


def calculate_risk_and_position(
    req: RiskCalculationRequest,
    schedule: ChargeSchedule,
    limits: RiskLimitsConfig,
) -> RiskCalculationResult:
    """Validate trade parameters and compute position size, R:R, charges, and net P&L."""
    if req.side == "BUY":
        if not (req.stop_loss < req.entry_price < req.target):
            raise ValueError("For BUY trades, stop_loss < entry_price < target is required.")
        risk_per_unit = req.entry_price - req.stop_loss
        reward_per_unit = req.target - req.entry_price
    else:
        if not (req.target < req.entry_price < req.stop_loss):
            raise ValueError("For SELL trades, target < entry_price < stop_loss is required.")
        risk_per_unit = req.stop_loss - req.entry_price
        reward_per_unit = req.entry_price - req.target

    max_risk_amount = round(req.capital * (req.risk_percent / 100.0), 2)
    recommended_qty = max(1, math.floor(max_risk_amount / risk_per_unit)) if max_risk_amount >= risk_per_unit else 0
    eff_qty = req.quantity if req.quantity is not None else recommended_qty

    warnings: List[str] = []
    if req.risk_percent > limits.max_risk_per_trade_pct:
        warnings.append(
            f"Requested risk {req.risk_percent:.2f}% exceeds configured per-trade limit ({limits.max_risk_per_trade_pct:.2f}%)."
        )
    if eff_qty == 0:
        warnings.append("Max risk amount is smaller than 1 unit's stop-loss distance (recommended quantity = 0).")

    position_value = round(eff_qty * req.entry_price, 2)
    gross_loss = round(eff_qty * risk_per_unit, 2)
    gross_profit = round(eff_qty * reward_per_unit, 2)

    if req.quantity is not None and gross_loss > max_risk_amount:
        warnings.append(
            f"Manual quantity {eff_qty} creates gross risk ₹{gross_loss:,.2f} > max risk budget ₹{max_risk_amount:,.2f}."
        )

    if eff_qty > 0:
        if req.side == "BUY":
            ch_target = calculate_roundtrip_charges(req.entry_price, req.target, eff_qty, req.exchange, schedule)
            ch_stop = calculate_roundtrip_charges(req.entry_price, req.stop_loss, eff_qty, req.exchange, schedule)
        else:
            ch_target = calculate_roundtrip_charges(req.target, req.entry_price, eff_qty, req.exchange, schedule)
            ch_stop = calculate_roundtrip_charges(req.stop_loss, req.entry_price, eff_qty, req.exchange, schedule)
    else:
        ch_target = ChargeBreakdown(brokerage=0, stt=0, exchange_txn=0, sebi_fee=0, stamp_duty=0, ipft=0, gst=0, total_charges=0)
        ch_stop = ch_target

    net_profit = round(gross_profit - ch_target.total_charges, 2)
    net_loss = round(gross_loss + ch_stop.total_charges, 2)
    rr_gross = round(reward_per_unit / risk_per_unit, 2)
    rr_net = round(net_profit / net_loss, 2) if net_loss > 0 else 0.0
    breakeven_pts = round(ch_target.total_charges / eff_qty, 4) if eff_qty > 0 else 0.0

    return RiskCalculationResult(
        side=req.side,
        exchange=req.exchange,
        capital=req.capital,
        risk_percent=req.risk_percent,
        max_risk_amount=max_risk_amount,
        recommended_quantity=recommended_qty,
        effective_quantity=eff_qty,
        position_value=position_value,
        risk_per_unit=round(risk_per_unit, 4),
        reward_per_unit=round(reward_per_unit, 4),
        gross_potential_loss=gross_loss,
        gross_potential_profit=gross_profit,
        charges_at_target=ch_target,
        charges_at_stop=ch_stop,
        net_potential_loss=net_loss,
        net_potential_profit=net_profit,
        risk_reward_gross=rr_gross,
        risk_reward_net=rr_net,
        breakeven_points=breakeven_pts,
        warnings=warnings,
    )
