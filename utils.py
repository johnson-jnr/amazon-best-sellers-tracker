import re


def parse_price(raw_price: str) -> float | None:
    if not raw_price or not raw_price.strip():
        return None
    numeric = re.search(r'[\d,]+\.?\d*', raw_price.strip())
    if not numeric:
        return None
    return float(numeric.group().replace(",", ""))
