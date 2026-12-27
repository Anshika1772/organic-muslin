"""
Money and rounding helpers following PRD Business Rules BR-P01 to BR-P10:
- All amounts stored as integers in minor units (paise, cents). Zero floating point math.
- Rounding: ROUND_HALF_UP per line item, then sum lines.
- Discount allocated proportionally across lines for accurate partial refunds (BR-P08, Section 33.3).
"""
from decimal import Decimal, ROUND_HALF_UP


def round_half_up_int(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def percent_of_minor(amount_minor: int, percent: int) -> int:
    if amount_minor <= 0 or percent <= 0:
        return 0
    return round_half_up_int(Decimal(amount_minor) * Decimal(percent) / Decimal(100))


def allocate_discount_proportionally(line_totals_minor: list[int], total_discount_minor: int) -> list[int]:
    """
    BR-P08 & Section 33.3:
    Split order-level discount proportionally across line items.
    Ensures exact sum == total_discount_minor (last non-zero line absorbs rounding remainder).
    """
    n = len(line_totals_minor)
    if n == 0 or total_discount_minor <= 0:
        return [0] * n

    subtotal = sum(line_totals_minor)
    if subtotal <= 0:
        return [0] * n

    capped_discount = min(total_discount_minor, subtotal)
    allocations: list[int] = []
    allocated_so_far = 0
    last_nonzero_idx = max((i for i, v in enumerate(line_totals_minor) if v > 0), default=0)

    for idx, line_total in enumerate(line_totals_minor):
        if line_total <= 0:
            allocations.append(0)
            continue
        if idx == last_nonzero_idx:
            allocations.append(max(0, min(line_total, capped_discount - allocated_so_far)))
        else:
            share = round_half_up_int(Decimal(capped_discount) * Decimal(line_total) / Decimal(subtotal))
            share = max(0, min(line_total, share))
            allocations.append(share)
            allocated_so_far += share

    return allocations


def extract_inclusive_tax_minor(line_net_minor: int, tax_rate_bps: int) -> int:
    """Extract tax included in a tax-inclusive price (tax_rate_bps e.g. 500 = 5.00%)."""
    if line_net_minor <= 0 or tax_rate_bps <= 0:
        return 0
    rate = Decimal(tax_rate_bps) / Decimal(10000)
    tax = Decimal(line_net_minor) * rate / (Decimal(1) + rate)
    return round_half_up_int(tax)


def calculate_exclusive_tax_minor(line_net_minor: int, tax_rate_bps: int) -> int:
    """Calculate tax on top of a tax-exclusive price."""
    if line_net_minor <= 0 or tax_rate_bps <= 0:
        return 0
    rate = Decimal(tax_rate_bps) / Decimal(10000)
    return round_half_up_int(Decimal(line_net_minor) * rate)


CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "GBP": "£",
    "EUR": "€",
    "CAD": "CA$",
    "AUD": "A$",
    "AED": "AED ",
    "SGD": "S$",
}


def format_minor(amount_minor: int, currency: str = "INR") -> str:
    symbol = CURRENCY_SYMBOLS.get(currency.upper(), f"{currency.upper()} ")
    major = Decimal(amount_minor) / Decimal(100)
    return f"{symbol}{major:,.2f}"
