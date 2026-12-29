"""Turn messy spreadsheet values into clean ones.

Each function returns a clean value or raises ValueError with a plain reason.
"""
import re
from datetime import date, datetime

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y")  # day comes first
PROGRAMMES = {"btechcse": "B.Tech CSE"}


def text(value, field):
    result = " ".join(str(value).split()) if value is not None else ""
    if not result:
        raise ValueError(f"{field} is missing")
    return result


def roll_no(value):
    result = re.sub(r"[\s-]", "", text(value, "roll number")).upper()
    if not re.fullmatch(r"\d{2}[A-Z]{2,4}\d{3}", result):
        raise ValueError(f"roll number '{value}' is not valid")
    return result


def name(value):
    return text(value, "name").title()


def programme(value):
    key = re.sub(r"[^a-z]", "", text(value, "programme").lower())
    if key not in PROGRAMMES:
        raise ValueError(f"programme '{value}' is not known")
    return PROGRAMMES[key]


def email(value):
    result = text(value, "email").lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", result):
        raise ValueError(f"email '{value}' is not valid")
    return result


def whole_number(value, field, low, high):
    raw = text(value, field)
    if not re.fullmatch(r"-?\d+(\.0+)?", raw):
        raise ValueError(f"{field} '{value}' is not a whole number")
    result = int(float(raw))
    if not low <= result <= high:
        raise ValueError(f"{field} {result} is outside {low} to {high}")
    return result


def rupees(value, field="amount"):
    """Accept 45000, '45,000', '₹45,000' and 'Rs. 45000'."""
    raw = re.sub(r"^(₹|rs\.?|inr)\s*", "", text(value, field), flags=re.IGNORECASE)
    return whole_number(raw.replace(",", ""), field, 1, 10_000_000)


def iso_date(value, field="date"):
    if isinstance(value, (date, datetime)):  # a real Excel date
        return value.strftime("%Y-%m-%d")
    raw = text(value, field)
    for pattern in DATE_FORMATS:
        try:
            return datetime.strptime(raw, pattern).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError(f"{field} '{value}' is not a valid date")
