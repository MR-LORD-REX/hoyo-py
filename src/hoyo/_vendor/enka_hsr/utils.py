import math
from decimal import Decimal, ROUND_HALF_UP, localcontext


def round_down(value: float, digits: int = 0) -> float:
    factor = 10**digits
    return math.floor(value * factor) / factor


def fixed(value: float, digits: int = 2) -> str:
    """Round an IEEE-754 value like JavaScript Number.toFixed for stat displays.

    Convert the actual binary value, rather than its shortened decimal string,
    so halfway cases follow the website's rounding and retain trailing zeroes.
    """
    with localcontext() as context:
        context.prec = 64
        result = Decimal.from_float(value).quantize(
            Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP
        )
    return format(result, f".{digits}f")
