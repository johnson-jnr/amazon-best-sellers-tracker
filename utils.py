import re


def parse_price(raw_price: str) -> tuple[float | None, str | None]:
    """Returns (numeric_value, currency_symbol) from a raw price string like '$14.99' or 'NGN 27245.97'."""
    if not raw_price or not raw_price.strip():
        return None, None
    raw_price = raw_price.strip()
    numeric = re.search(r'[\d,]+\.?\d*', raw_price)
    if not numeric:
        return None, None
    price = float(numeric.group().replace(",", ""))
    currency = raw_price[:numeric.start()].strip() or None
    return price, currency
