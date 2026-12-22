"""Sell-now vs hold decision support.

Pure calculation over user-supplied inputs — no prices are fetched or
invented here. The output is cautious decision support, not a guarantee:
it compares expected net realisation after storage, transport, and an
explicit spoilage assumption, and it uses the forecast range (when given)
to avoid recommending "hold" on a point estimate alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Perishability(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# Default spoilage assumptions, percent of remaining quantity lost per day.
# These are transparent planning assumptions, overridable per request —
# not measured crop-loss statistics.
DEFAULT_SPOILAGE_PERCENT_PER_DAY: dict[Perishability, float] = {
    Perishability.LOW: 0.05,    # e.g. dry grains/oilseeds in decent storage
    Perishability.MEDIUM: 0.20,  # e.g. potato/onion type produce
    Perishability.HIGH: 0.80,   # highly perishable produce
}


class Recommendation(str, Enum):
    SELL_NOW = "sell_now"
    LEAN_SELL_NOW = "lean_sell_now"
    UNCERTAIN = "uncertain"
    HOLD_MAY_BE_BENEFICIAL = "hold_may_be_beneficial"


@dataclass(frozen=True)
class SellHoldInputs:
    quantity_quintals: float
    current_price_per_quintal: float
    forecast_price_per_quintal: float
    days_to_hold: int
    storage_cost_per_quintal_per_day: float = 0.0
    transport_cost_now_total: float = 0.0
    transport_cost_later_total: float | None = None  # defaults to transport now
    forecast_lower_per_quintal: float | None = None
    forecast_upper_per_quintal: float | None = None
    perishability: Perishability = Perishability.MEDIUM
    spoilage_percent_per_day: float | None = None  # overrides perishability default

    def validate(self) -> None:
        if self.quantity_quintals <= 0:
            raise ValueError("quantity_quintals must be greater than 0")
        if self.current_price_per_quintal <= 0:
            raise ValueError("current_price_per_quintal must be greater than 0")
        if self.forecast_price_per_quintal <= 0:
            raise ValueError("forecast_price_per_quintal must be greater than 0")
        if not 1 <= self.days_to_hold <= 90:
            raise ValueError("days_to_hold must be between 1 and 90")
        for name in (
            "storage_cost_per_quintal_per_day",
            "transport_cost_now_total",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must not be negative")
        if self.transport_cost_later_total is not None and self.transport_cost_later_total < 0:
            raise ValueError("transport_cost_later_total must not be negative")
        lower, upper = self.forecast_lower_per_quintal, self.forecast_upper_per_quintal
        if (lower is None) != (upper is None):
            raise ValueError("forecast lower and upper bounds must be supplied together")
        if lower is not None and upper is not None:
            if lower <= 0 or upper <= 0:
                raise ValueError("forecast bounds must be greater than 0")
            if lower > upper:
                raise ValueError("forecast_lower_per_quintal must not exceed forecast_upper_per_quintal")
        if self.spoilage_percent_per_day is not None and not (
            0 <= self.spoilage_percent_per_day < 100
        ):
            raise ValueError("spoilage_percent_per_day must be between 0 and 100")


@dataclass(frozen=True)
class SellHoldResult:
    recommendation: Recommendation
    explanation: str
    warnings: list[str]
    quantity_quintals: float
    remaining_quantity_quintals: float
    spoilage_percent_per_day: float
    expected_spoilage_quintals: float
    revenue_sell_now: float
    revenue_hold_expected: float
    revenue_hold_lower: float | None
    revenue_hold_upper: float | None
    net_gain_expected: float
    net_gain_lower: float | None
    net_gain_upper: float | None
    net_gain_per_quintal_expected: float
    storage_cost_total: float
    transport_cost_now_total: float
    transport_cost_later_total: float
    break_even_forecast_price_per_quintal: float
    disclaimer: str


def _money(value: float) -> float:
    return round(value, 2)


def evaluate_sell_hold(inputs: SellHoldInputs) -> SellHoldResult:
    inputs.validate()

    spoilage_rate = (
        inputs.spoilage_percent_per_day
        if inputs.spoilage_percent_per_day is not None
        else DEFAULT_SPOILAGE_PERCENT_PER_DAY[inputs.perishability]
    )
    remaining = inputs.quantity_quintals * (1 - spoilage_rate / 100) ** inputs.days_to_hold
    storage_total = (
        inputs.storage_cost_per_quintal_per_day
        * inputs.quantity_quintals
        * inputs.days_to_hold
    )
    transport_later = (
        inputs.transport_cost_later_total
        if inputs.transport_cost_later_total is not None
        else inputs.transport_cost_now_total
    )

    revenue_now = (
        inputs.quantity_quintals * inputs.current_price_per_quintal
        - inputs.transport_cost_now_total
    )

    def revenue_hold(price_per_quintal: float) -> float:
        return remaining * price_per_quintal - storage_total - transport_later

    revenue_expected = revenue_hold(inputs.forecast_price_per_quintal)
    revenue_lower = (
        revenue_hold(inputs.forecast_lower_per_quintal)
        if inputs.forecast_lower_per_quintal is not None
        else None
    )
    revenue_upper = (
        revenue_hold(inputs.forecast_upper_per_quintal)
        if inputs.forecast_upper_per_quintal is not None
        else None
    )
    net_expected = revenue_expected - revenue_now
    net_lower = revenue_lower - revenue_now if revenue_lower is not None else None
    net_upper = revenue_upper - revenue_now if revenue_upper is not None else None

    break_even = (revenue_now + storage_total + transport_later) / remaining

    # Require a meaningful margin (>2% of sell-now revenue) before suggesting
    # holding, because forecasts are uncertain and cash has its own value.
    margin_threshold = 0.02 * max(revenue_now, 0)
    warnings: list[str] = []
    if inputs.perishability is Perishability.HIGH and inputs.days_to_hold > 14:
        warnings.append(
            "Highly perishable produce held beyond 14 days carries substantial spoilage risk."
        )
    if net_lower is None:
        warnings.append(
            "No forecast range was supplied, so this uses a single point forecast; "
            "treat the recommendation as less reliable."
        )

    if net_upper is not None and net_upper <= 0:
        recommendation = Recommendation.SELL_NOW
        explanation = (
            "Even at the optimistic end of the forecast range, holding does not "
            "cover storage, transport, and expected spoilage."
        )
    elif net_lower is not None and net_lower > margin_threshold:
        recommendation = Recommendation.HOLD_MAY_BE_BENEFICIAL
        explanation = (
            "Even at the cautious end of the forecast range, the expected gain "
            "from holding clears costs by a meaningful margin."
        )
    elif net_expected <= 0:
        recommendation = Recommendation.LEAN_SELL_NOW
        explanation = (
            "At the expected forecast price, holding does not beat selling now "
            "after storage, transport, and expected spoilage."
        )
    elif net_expected > margin_threshold and net_lower is None:
        recommendation = Recommendation.UNCERTAIN
        explanation = (
            "The point forecast suggests holding could pay, but without a "
            "forecast range the uncertainty is too high for a firm suggestion."
        )
    else:
        recommendation = Recommendation.UNCERTAIN
        explanation = (
            "The expected gain from holding is small or uncertain relative to "
            "costs and forecast range. Consider selling part now and holding part."
        )

    return SellHoldResult(
        recommendation=recommendation,
        explanation=explanation,
        warnings=warnings,
        quantity_quintals=_money(inputs.quantity_quintals),
        remaining_quantity_quintals=round(remaining, 4),
        spoilage_percent_per_day=spoilage_rate,
        expected_spoilage_quintals=round(inputs.quantity_quintals - remaining, 4),
        revenue_sell_now=_money(revenue_now),
        revenue_hold_expected=_money(revenue_expected),
        revenue_hold_lower=_money(revenue_lower) if revenue_lower is not None else None,
        revenue_hold_upper=_money(revenue_upper) if revenue_upper is not None else None,
        net_gain_expected=_money(net_expected),
        net_gain_lower=_money(net_lower) if net_lower is not None else None,
        net_gain_upper=_money(net_upper) if net_upper is not None else None,
        net_gain_per_quintal_expected=_money(net_expected / inputs.quantity_quintals),
        storage_cost_total=_money(storage_total),
        transport_cost_now_total=_money(inputs.transport_cost_now_total),
        transport_cost_later_total=_money(transport_later),
        break_even_forecast_price_per_quintal=_money(break_even),
        disclaimer=(
            "Decision support only, based on the prices and costs supplied and an "
            "explicit spoilage assumption. Future market prices are not guaranteed."
        ),
    )
