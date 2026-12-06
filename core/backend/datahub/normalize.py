"""Turn text cells into clean values: names, numbers, yes/no flags, dates."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

DATE_PATTERNS = {
    "DD/MM/YYYY": "%d/%m/%Y",
    "MM/DD/YYYY": "%m/%d/%Y",
    "YYYY-MM-DD": "%Y-%m-%d",
    "DD-MM-YYYY": "%d-%m-%Y",
    "DD.MM.YYYY": "%d.%m.%Y",
}
TIME_PARTS = ("", " %H:%M", " %H:%M:%S", " %I:%M %p", " %I:%M:%S %p")
# ISO dates are never ambiguous, so they are always accepted (Excel dates arrive like this).
ISO_FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M")

_NOT_WORD = re.compile(r"[^0-9a-z ]+")
_SPACES = re.compile(r"\s+")
_MONEY_NOISE = re.compile(r"(?i)(pkr|rs\.?|usd|\$|,|\s)")
_YES = {"yes", "y", "true", "1", "refund", "return", "returned", "r", "x"}


def text(value: object) -> str | None:
    """Trimmed text, or None for an empty cell."""
    if value is None:
        return None
    result = str(value).strip()
    return result if result and result.lower() not in {"nan", "null", "none"} else None


def name_key(name: str) -> str:
    """Lower case, symbols removed, single spaces: 'Lay's  Masala-50g' -> 'lay s masala 50g'."""
    return _SPACES.sub(" ", _NOT_WORD.sub(" ", name.lower())).strip()


def decimal(value: str) -> Decimal:
    """'1,250.50' or 'Rs 1250.50' -> Decimal('1250.50'). Raises ValueError."""
    cleaned = _MONEY_NOISE.sub("", value)
    try:
        result = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(value) from exc
    if not result.is_finite():
        raise ValueError(value)
    return result


def yes(value: str | None) -> bool:
    return bool(value) and value.strip().lower() in _YES


class DateParser:
    """Parse dates written in the store's date format (plus ISO). Remembers the last match."""

    def __init__(self, date_format: str):
        base = DATE_PATTERNS[date_format]
        self.formats = [base + t for t in TIME_PARTS] + list(ISO_FORMATS)
        self._last = self.formats[0]

    def parse(self, value: str) -> datetime:
        value = _SPACES.sub(" ", value.strip())
        for fmt in (self._last, *self.formats):
            try:
                result = datetime.strptime(value, fmt)
            except ValueError:
                continue
            self._last = fmt
            return result
        raise ValueError(value)

    def parse_date(self, value: str) -> date:
        return self.parse(value).date()
