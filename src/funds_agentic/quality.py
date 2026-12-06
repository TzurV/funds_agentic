"""Cross-record checks and the shared console/manifest quality summary."""
from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from .inputs import factsheet_key
from .models import FUND_PERIODS, QUARTILE_COLUMNS, SECTOR_PERIODS, RunResult
from .parsing import clean


def validate_coverage(result: RunResult) -> None:
    sectors = {clean(row.name).casefold() for row in result.sectors}
    missing = {}
    seen_isins = {}
    seen_urls = {}
    for fund in result.funds:
        sector = clean(fund.sector or "").casefold()
        if fund.field_status.get("Sector") == "extraction_error":
            status = "extraction_error"
        elif not sector:
            status = "missing_classification"
        elif sector in {"ia unclassified", "ia not yet assigned"}:
            status = "unclassified"
        elif sector in sectors:
            status = "matched"
        elif sector.startswith("ia "):
            status = "missing_ia_sector"
            missing[sector] = fund.sector
        elif sector.startswith(("fo ", "it ", "pn ", "gbl etf ", "etf ", "lf ")):
            status = "outside_ia_universe"
        else:
            status = "missing_classification"
        fund.sector_comparison_status = status
        if status == "missing_classification":
            fund.warnings.append(f"Missing or unrecognised classification: {fund.sector!r}")
        url_key = factsheet_key(fund.url) or fund.normalized_url or fund.url
        previous = seen_urls.get(url_key) or seen_isins.get(fund.isin)
        if previous:
            result.duplicate_funds += 1
            if ((fund.isin and previous.isin and fund.isin != previous.isin)
                    or (fund.hold, fund.holding_pct) != (previous.hold, previous.holding_pct)
                    or fund.performance != previous.performance):
                result.conflicting_records += 1
            result.errors.append(f"Duplicate share class {fund.isin or url_key}: {previous.url} and {fund.url}")
        seen_urls[url_key] = fund
        if fund.isin:
            seen_isins[fund.isin] = fund
    result.missing_ia_sectors = sorted(missing.values())
    if missing:
        result.warnings.append("Missing IA sectors: " + ", ".join(result.missing_ia_sectors))
    if not result.sectors:
        result.errors.append("Sector collection is empty")
    if not result.funds:
        result.errors.append("No funds could be extracted")
    elif not any(value is not None for f in result.funds for value in f.performance.values()):
        result.errors.append("No usable fund returns across the requested dataset")


def check_history(result: RunResult, root: Path) -> None:
    latest = root / "latest.json"
    history = {}
    prior_isins = {}
    if latest.exists():
        pointer = json.loads(latest.read_text(encoding="utf-8"))
        with (root / pointer["snapshot"] / pointer["funds_csv"]).open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                history[factsheet_key(row["url"]) or row["url"]] = row
                if row.get("isin"):
                    prior_isins[row["isin"]] = row
    today = datetime.fromisoformat(result.meta.retrieved_at).date()
    for fund in result.funds:
        prior = history.get(factsheet_key(fund.url) or fund.url) or prior_isins.get(fund.isin)
        if prior:
            if fund.isin and prior.get("isin") and fund.isin != prior["isin"]:
                result.errors.append(f"{fund.url}: ISIN changed from {prior['isin']} to {fund.isin}")
            for key, value in (("fundName", fund.name), ("Sector", fund.sector)):
                if value and prior.get(key) and prior[key] != value:
                    fund.warnings.append(f"{key} changed from {prior[key]!r} to {value!r}")
        for label, date in (("price", fund.price_date), ("performance", fund.source_date)):
            if date:
                try:
                    age = (today - datetime.strptime(date, "%d/%m/%Y").date()).days
                except ValueError:
                    fund.warnings.append(f"Invalid {label} date: {date}")
                    continue
                if age < 0 or age > 31:
                    fund.warnings.append(f"Check {label} effective date {date} ({age} days before extraction)")


def summary(result: RunResult) -> dict:
    comparisons = Counter(f.sector_comparison_status for f in result.funds)
    fields = Counter(status for f in result.funds for status in f.field_status.values())
    partial = sum(bool(f.warnings) or f.sector_comparison_status == "missing_ia_sector" for f in result.funds)
    missing = {key: sum(f.performance[key] is None for f in result.funds) for key in FUND_PERIODS}
    for key, attr in (("FERisk", "fe_risk"), ("Quartile", "quartile"), ("price", "price")):
        missing[key] = sum(getattr(f, attr) is None for f in result.funds)
    missing.update({column: sum(getattr(f, column) is None for f in result.funds) for column in QUARTILE_COLUMNS})
    sector_count = result.retrieved_sector_rows or len(result.sectors)
    unique = len(result.observed_sector_keys or {clean(s.name).casefold() for s in result.sectors})
    warnings = list(result.warnings)
    warnings.extend(f"{f.url}: {message}" for f in result.funds for message in f.warnings)
    quality = "FAIL" if result.errors else "PASS_WITH_WARNINGS" if warnings else "PASS"
    return {
        "extracted_at": result.meta.retrieved_at, "quality_status": quality,
        "requested_funds": result.requested, "successful_funds": len(result.funds) - partial,
        "partial_funds": partial, "failed_funds": result.requested - len(result.funds),
        "unique_fund_identifiers": len({f.isin or factsheet_key(f.url) or f.url for f in result.funds}),
        "retrieved_sectors": sector_count, "unique_sectors": unique,
        "duplicate_records": len(result.duplicate_input_urls) + result.duplicate_funds + sector_count - unique,
        "conflicting_records": result.conflicting_records,
        "matched_funds": comparisons["matched"], "outside_ia_universe": comparisons["outside_ia_universe"],
        "unclassified": comparisons["unclassified"], "missing_ia_sectors": result.missing_ia_sectors,
        "missing_ia_sector_count": len(result.missing_ia_sectors), "comparison_counts": dict(comparisons),
        "missing_fund_values": missing, "field_status_counts": dict(fields),
        "missing_sector_values": {k: sum(s.performance[k] is None for s in result.sectors) for k in SECTOR_PERIODS},
        "warnings": warnings, "errors": result.errors,
    }
