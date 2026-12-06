"""Pure cell-based parsing. Missing cells keep their original periods."""
from __future__ import annotations
import math
import re

class ExtractionError(ValueError):
    """Source structure or a value cannot be interpreted safely."""

class IdentityError(ExtractionError):
    """Evidence identifies a different share class."""

MISSING = {"not applicable", "", "-", "--", "\u2014", "\u2013", "n/a", "na", "n.a.", "not available"}

def clean(text: str) -> str:
    return " ".join(text.split())

def cell_status(value: str | None) -> str:
    if value is None or not clean(value):
        return "missing"
    token = clean(value).casefold()
    if token == "not applicable":
        return "not_applicable"
    return "unavailable" if token in MISSING else "extracted"


def valid_isin(raw: str) -> str:
    value = clean(raw).upper()
    if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", value):
        digits = "".join(str(int(char, 36)) for char in value)
        total = 0
        for index, char in enumerate(reversed(digits)):
            n = int(char) * (2 if index % 2 else 1)
            total += n // 10 + n % 10
        if total % 10 == 0:
            return value
    raise ExtractionError(f"Invalid ISIN: {raw!r}")


def period(text: str) -> str | None:
    match = re.fullmatch(r"(1|3|5|6)\s*(m|y)(?:\s*\(%?\))?", clean(text).lower())
    return "".join(match.groups()) if match else None

def number(text: str) -> float | None:
    value = clean(text).lower().replace("\u2212", "-").removesuffix("%").strip()
    if value in MISSING:
        return None
    if "," in value and not re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?", value):
        raise ExtractionError(f"Invalid numeric grouping: {text!r}")
    try:
        result = float(value.replace(",", ""))
    except ValueError as exc:
        raise ExtractionError(f"Unrecognized numeric cell: {text!r}") from exc
    if not math.isfinite(result):
        raise ExtractionError(f"Non-finite numeric cell: {text!r}")
    return result

def header_map(cells: list[str], required: tuple[str, ...]) -> dict[str, int]:
    positions = {}
    for index, cell in enumerate(cells):
        key = period(cell)
        if key in required:
            if key in positions:
                raise ExtractionError(f"Duplicate performance header: {key}")
            positions[key] = index
    if set(positions) != set(required):
        raise ExtractionError("Required performance headers are missing")
    return positions

def performance(cells: list[str], positions: dict[str, int]) -> dict[str, float | None]:
    if max(positions.values()) >= len(cells):
        raise ExtractionError("Performance row is shorter than its headers")
    return {key: number(cells[index]) for key, index in positions.items()}

def labeled_row(rows: list[list[str]], label: str) -> list[str] | None:
    matches = [row for row in rows if row and clean(row[0]).casefold().rstrip(":") == label.casefold().rstrip(":")]
    if len(matches) > 1:
        raise ExtractionError(f"Ambiguous table row: {label}")
    return matches[0] if matches else None

def ranking(value: str) -> int | None:
    text = clean(value)
    if text.lower() in MISSING:
        return None
    if not re.fullmatch(r"(?:[1-4]|1st|2nd|3rd|4th)", text, re.I):
        raise ExtractionError(f"Invalid quartile: {value!r}")
    return int(text[0])
