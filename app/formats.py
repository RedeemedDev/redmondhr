"""Display formats for employee fields.

Formatting never blocks a save. A value that does not match a pattern is
stored and shown as typed (trimmed). The same rules run in the browser
when you leave a field, and here when a form is saved without JavaScript.
"""
from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y")
MIN_DATE_YEAR = 1900
MAX_DATE_YEAR = 2100
_WAGE_STORED = re.compile(r"\d+\.\d{2}")
_POSTAL = re.compile(
    r"\b([ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z])[ -]?(\d[ABCEGHJ-NPRSTV-Z]\d)\b",
    re.IGNORECASE,
)
_PHONE_EXT = re.compile(
    r"^(.*?)(?:\s*(?:ext\.?|extension|x)\s*(\d+))\s*$",
    re.IGNORECASE,
)


def normalize_date(value: str | None) -> str:
    """YYYY-MM-DD when the text is a real date from 1900 through 2100.

    A date outside that year range is ignored (returned blank). Text that is
    not a date is left as typed.
    """
    raw = (value or "").strip()
    if not raw:
        return ""
    year_first = re.fullmatch(r"(\d+)-(\d{2})-(\d{2})", raw)
    if year_first and not (MIN_DATE_YEAR <= int(year_first.group(1)) <= MAX_DATE_YEAR):
        return ""
    for fmt in _DATE_FORMATS:
        try:
            parsed = datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
        if MIN_DATE_YEAR <= parsed.year <= MAX_DATE_YEAR:
            return parsed.isoformat()
        return ""
    return raw


def canonical_date(value: str | None) -> str | None:
    """A real YYYY-MM-DD, or None when the text is blank or not a date."""
    raw = (value or "").strip()
    if not raw:
        return None
    normalized = normalize_date(raw)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", normalized):
        return None
    try:
        datetime.strptime(normalized, "%Y-%m-%d")
    except ValueError:
        return None
    return normalized


def normalize_phone(value: str | None) -> str:
    """(416) 555-1234 when there are 10 digits. Extensions stay on the end.

    Anything else is left as typed.
    """
    raw = (value or "").strip()
    if not raw:
        return ""
    main = raw
    extension = ""
    match = _PHONE_EXT.match(raw)
    if match and match.group(1).strip():
        main = match.group(1).strip().rstrip(" ,;-")
        extension = match.group(2)
    digits = re.sub(r"\D", "", main)
    if len(digits) != 10:
        return raw
    formatted = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    if extension:
        return f"{formatted} x{extension}"
    return formatted


def normalize_wage(value: str | None) -> str:
    """Hourly wage, stored without a dollar sign when the rule matches.

    A decimal point means dollars (25.5 -> 25.50).
    Digits only, 1 or 2 of them, are whole dollars (25 -> 25.00).
    Digits only, 3 or 4 of them, use the last two as cents (2550 -> 25.50, 875 -> 8.75).
    Five or more digits and no decimal, or any other text, stay as typed.
    A leading $ and a trailing /hr are ignored when deciding.
    """
    raw = (value or "").strip()
    if not raw:
        return ""
    body = re.sub(r"(?i)\s*(?:/hr|/hour|per hour)\s*$", "", raw).strip()
    body = body.replace("$", "").replace(" ", "")
    if "." in body:
        numeric = body.replace(",", "")
        if re.fullmatch(r"\d*\.\d*", numeric) and numeric not in {".", ""}:
            try:
                number = Decimal(numeric)
            except InvalidOperation:
                return raw
            quantized = number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            return f"{quantized:.2f}"
        return raw
    if re.fullmatch(r"\d+", body):
        if len(body) >= 5:
            return raw
        if len(body) <= 2:
            return f"{int(body)}.00"
        cents = (Decimal(body) / Decimal(100)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return f"{cents:.2f}"
    return raw


def display_wage(value: str | None) -> str:
    """$25.50 when the wage rule matches. Otherwise the stored text."""
    raw = (value or "").strip()
    if not raw:
        return ""
    stored = normalize_wage(raw)
    if _WAGE_STORED.fullmatch(stored):
        return f"${stored}"
    return stored


def normalize_drivers_license(value: str | None) -> str:
    """A1234-56789-01234 for one letter and 14 digits. Otherwise as typed."""
    raw = (value or "").strip()
    if not raw:
        return ""
    compact = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
    if re.fullmatch(r"[A-Z]\d{14}", compact):
        return f"{compact[0]}{compact[1:5]}-{compact[5:10]}-{compact[10:15]}"
    return raw


def normalize_health_card(value: str | None) -> str:
    """1234-567-890 or 1234-567-890-AB. Otherwise as typed."""
    raw = (value or "").strip()
    if not raw:
        return ""
    compact = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
    match = re.fullmatch(r"(\d{10})([A-Z]{2})?", compact)
    if not match:
        return raw
    digits = match.group(1)
    formatted = f"{digits[:4]}-{digits[4:7]}-{digits[7:10]}"
    version = match.group(2)
    if version:
        return f"{formatted}-{version}"
    return formatted


def normalize_address(value: str | None) -> str:
    """Format a Canadian postal code in an address as A1A 1A1."""
    raw = (value or "").strip()
    if not raw:
        return ""

    def repl(match: re.Match[str]) -> str:
        return f"{match.group(1).upper()} {match.group(2).upper()}"

    return _POSTAL.sub(repl, raw)
