"""Geometry helpers."""


def area(w: float, h: float) -> float:
    """Return area."""
    if w < 0 or h < 0:
        raise ValueError("negative")
    return w * h


def scale(w: float, k: float) -> float:
    """Scale a width."""
    return w * k


def clamp(v: float, lo: float, hi: float) -> float:
    """Clamp a value."""
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v
