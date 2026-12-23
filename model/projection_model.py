import math
from numbers import Real


def _finite_number(name, value):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite number")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def _gross_margin(value):
    margin = _finite_number("gross_margin", value)
    if margin > 1:
        raise ValueError("gross_margin must not exceed 100%; use a decimal (0.34 for 34%)")
    return margin


def project_financials(last_revenue, growth_rate, gross_margin):
    last_revenue = _finite_number("last_revenue", last_revenue)
    growth_rate = _finite_number("growth_rate", growth_rate)
    gross_margin = _gross_margin(gross_margin)
    if last_revenue <= 0:
        raise ValueError("last_revenue must be positive")
    if growth_rate < -1:
        raise ValueError("growth_rate must not be below -100%")

    revenue = last_revenue * (1 + growth_rate)
    gross_profit = revenue * gross_margin
    cost = revenue - gross_profit

    return {
        "revenue": _finite_number("projected revenue", revenue),
        "gross_profit": _finite_number("projected gross profit", gross_profit),
        "cost": _finite_number("projected cost", cost),
        "gross_margin": gross_margin,
    }


def calculate_break_even_revenue(fixed_cost_pool, gross_margin):
    fixed_cost_pool = _finite_number("fixed_cost_pool", fixed_cost_pool)
    gross_margin = _gross_margin(gross_margin)
    if fixed_cost_pool < 0:
        raise ValueError("fixed_cost_pool must be nonnegative")
    if gross_margin <= 0:
        return None
    return _finite_number("break-even revenue", fixed_cost_pool / gross_margin)
