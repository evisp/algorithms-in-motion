"""Timing helpers. Every movement in the series is eased, never linear."""


def clamp(t: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return min(max(t, lo), hi)


def phase(t: float, start: float, end: float) -> float:
    """Progress of time t through [start, end], as 0..1."""
    return clamp((t - start) / (end - start))


def ease_out(t: float) -> float:
    """Fast start, gentle stop (cubic)."""
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    """Gentle start and stop (smoothstep)."""
    t = clamp(t)
    return t * t * (3 - 2 * t)


def pop(t: float) -> float:
    """0 -> overshoot to 1.25 -> settle at 1. For things that appear."""
    t = clamp(t)
    if t < 0.6:
        return 1.25 * ease_out(t / 0.6)
    return 1.25 - 0.25 * ease_in_out((t - 0.6) / 0.4)
