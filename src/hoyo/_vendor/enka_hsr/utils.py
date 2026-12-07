import math


def round_down(value: float, digits: int = 0) -> float:
    factor = 10**digits
    return math.floor(value * factor) / factor
