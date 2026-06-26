import re


def parse_price(raw_price: str) -> float | None:
    if not raw_price or not raw_price.strip():
        return None
    match = re.search(r'\$([\d,]+\.?\d*)', raw_price.strip())
    if not match:
        return None
    return float(match.group(1).replace(",", ""))
