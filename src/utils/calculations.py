"""Formatting and safe analytical helpers."""

from typing import Optional


def fmt_inr(value: float, decimals: int = 2) -> str:
    """Format a number in Indian Rupee notation (compact Cr/L for large values)."""
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:,.{decimals}f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:,.{decimals}f} L"
    return f"{sign}₹{v:,.{decimals}f}"


def fmt_inr_exact(value: float, decimals: int = 2) -> str:
    """Format exact INR value with commas."""
    sign = "-" if value < 0 else ""
    return f"{sign}₹{abs(value):,.{decimals}f}"


def fmt_pct(value: float, decimals: int = 2) -> str:
    """Format a percentage already in 0..100 scale."""
    return f"{value:.{decimals}f}%"


def fmt_p_value(p: Optional[float]) -> str:
    """Format a statistical p-value cleanly."""
    if p is None:
        return "N/A"
    if p < 0.0001:
        return "< 0.0001"
    return f"{p:.4f}"


def benjamini_hochberg(p_values):
    """Apply Benjamini-Hochberg FDR adjustment to a sequence of p-values."""
    import numpy as np

    p = np.asarray(p_values, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order]
    adj = ranked * n / (np.arange(1, n + 1))
    # Enforce monotonicity from largest to smallest
    for i in range(n - 2, -1, -1):
        adj[i] = min(adj[i], adj[i + 1])
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty_like(adj)
    out[order] = adj
    return out

