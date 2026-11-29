from decimal import Decimal, ROUND_HALF_UP
from bson.decimal128 import Decimal128

def to_decimal(val) -> Decimal:
    """Safely convert float, int, str, or Decimal128 to Python Decimal."""
    if val is None:
        return Decimal('0.00')
    if isinstance(val, Decimal128):
        return val.to_decimal()
    if isinstance(val, (int, str)):
        return Decimal(str(val)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if isinstance(val, float):
        # Convert through string to avoid float binary inaccuracies
        return Decimal(f"{val:.2f}").quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if isinstance(val, Decimal):
        return val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return Decimal(str(val))

def to_decimal128(val) -> Decimal128:
    """Convert to BSON Decimal128 for MongoDB storage."""
    d = to_decimal(val)
    return Decimal128(d)

def format_inr(val) -> str:
    """Format decimal amount as INR currency string (e.g. 12,345.00)."""
    d = to_decimal(val)
    return f"{d:,.2f}"
