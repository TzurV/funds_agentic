"""Regression cases for Trustnet's cumulative tables, share classes and run contract."""
import csv
import json
from contextlib import nullcontext
from pathlib import Path

import pandas as pd
import pytest

from funds_agentic import service
from funds_agentic.collection import parse_fund_tables, validate_sectors
from funds_agentic.inputs import rows_from_frame
from funds_agentic.models import Config, FUND_PERIODS, InputFund, RunMeta, RunResult, SectorRecord
from funds_agentic.parsing import ExtractionError, IdentityError
from funds_agentic.publishing import publish_result
from funds_agentic.quality import check_history, summary, validate_coverage


URL = "https://www.trustnet.com/factsheets/o/0ze2/fund"
ISIN = "GB00B77HHZ62"
SECTOR = SectorRecord(name="IA Global", performance=dict.fromkeys(("1m", *FUND_PERIODS), 0))
# Additional leading period on some factsheets; zero, negative and missing cells.
TABLE = [["Key", "1 m", "3 m", "6 m", "1 y", "3 y", "5 y"],
         ["Fund", "8", "-1.3", "0", "4", "12", "-"]]


def fund(sector="IA Global", risk="75", ranks=("2", "4", "-", "2", "3"), url=URL, extra=(), expected=None):
    table = list(TABLE)
    if ranks is not None:
        table.append(["Quartile Ranking", "1", *ranks])
    details = [["Mid price", "122.00p (01/12/2026)"], ["ISIN", ISIN], *extra]
    if risk is not None:
        details.append(["FE fundinfo Risk Score", risk])
    return parse_fund_tables("Fund", [table, details], InputFund(url=url, expected_isin=expected), sector, None)


def run_with(*funds):
    return RunResult(meta=RunMeta.now(), requested=len(funds), funds=list(funds), sectors=[SECTOR])


@pytest.mark.parametrize(("label", "expected"), [("IA Global", "matched"), ("IA Unclassified", "unclassified"),
    ("IA Not Yet Assigned", "unclassified"), ("FO Equity", "outside_ia_universe"), ("IT Global", "outside_ia_universe"),
    ("PN Mixed", "outside_ia_universe"), ("Gbl ETF Equity - USA", "outside_ia_universe"),
    ("IA Some New Sector", "missing_ia_sector"), (None, "missing_classification")])
def test_comparison_and_quality(label, expected):
    result = run_with(fund(label))
    validate_coverage(result)
    report = summary(result)
    assert result.funds[0].sector == label and result.funds[0].sector_comparison_status == expected
    unexpected = expected in {"missing_ia_sector", "missing_classification"}
    assert report["quality_status"] == ("PASS_WITH_WARNINGS" if unexpected else "PASS")
    assert report["missing_ia_sector_count"] == int(expected == "missing_ia_sector")
    assert report["successful_funds"] + report["partial_funds"] == 1


@pytest.mark.parametrize(("value", "outcome"), [(None, "missing"), ("", "missing"), ("N/A", "unavailable"),
    ("not applicable", "not_applicable"), ("-", "unavailable"), ("rated", "extraction_error"), ("-2", "extraction_error")])
def test_missing_risk_keeps_the_record(value, outcome):
    f = fund(risk=value)
    assert f.fe_risk is None and f.field_status["FERisk"] == outcome
    assert bool(f.warnings) == (outcome in {"missing", "extraction_error"})
    assert f.performance["3m"] == -1.3 and f.performance["6m"] == 0 and f.performance["5y"] is None


@pytest.mark.parametrize(("ranks", "value", "status"), [(("3", "-", "-", "1", "2"), 3, "extracted"),
    (("-", "4", "2", "1", "3"), None, "unavailable"), (None, None, "missing"),
    (("5",), None, "extraction_error")])
def test_quartile_period_and_availability(ranks, value, status):
    f = fund(ranks=ranks)
    assert f.quartile == value and f.field_status["Quartile"] == status


@pytest.mark.parametrize(("ranks", "expected", "states"), [
    (("1", "2", "3", "4", "1"), (1, 2, 3, 4, 1), ("extracted",) * 5),
    (("-", "2", "not applicable", "4", ""), (None, 2, None, 4, None),
     ("unavailable", "extracted", "not_applicable", "extracted", "missing")),
    (("-", "-", "-", "-", "-"), (None,) * 5, ("unavailable",) * 5),
])
def test_period_specific_quartiles(ranks, expected, states, tmp_path):
    record = fund(ranks=ranks)
    columns = tuple(f"quartile_{period}" for period in FUND_PERIODS)
    assert tuple(getattr(record, col) for col in columns) == expected
    assert tuple(record.field_status[col] for col in columns) == states
    assert record.quartile == record.quartile_3m
    result = run_with(record)
    publish_result(result, Config(input_path="x", output_dir=tmp_path))
    with Path(result.funds_csv).open(newline="") as handle:
        row = next(csv.DictReader(handle))
    assert tuple(int(row[col]) if row[col] else None for col in columns) == expected
    assert row["Quartile"] == row["quartile_3m"]


def test_share_class_identity_and_tracking_parameters(tmp_path):
    source = URL + "?utm_campaign=sample&view=x#chart"
    frame = pd.DataFrame({"url": [source, URL + "?view=x", URL + "?view=y"], "isin": [ISIN] * 3})
    inputs = rows_from_frame(frame, Config(input_path="x", output_dir=tmp_path), excel=True)
    assert len(inputs) == 2 and inputs[0].source_url == source
    assert inputs[0].duplicate_urls == [URL + "?view=x"] and inputs[0].expected_isin == ISIN
    with pytest.raises(IdentityError, match="Expected ISIN"):
        fund(expected="GB0030938038")
    with pytest.raises(IdentityError, match="Citicode"):
        fund(extra=[["Citicode", "OTHER"]])
    assert fund(extra=[["Citicode", "0ZE2"]]).isin == ISIN
    assert fund(extra=[["Performance as at", "2026-11-20"]]).source_date == "20/11/2026"


def test_same_name_different_classes_and_duplicate_isin():
    a = fund()
    b = fund(url=URL.replace("0ze2", "mg48"))
    b.isin = "GB0030938038"
    distinct = run_with(a, b)
    validate_coverage(distinct)
    assert summary(distinct)["unique_fund_identifiers"] == 2 and not distinct.errors
    b.isin = a.isin
    b.hold = True
    duplicate = run_with(a, b)
    validate_coverage(duplicate)
    report = summary(duplicate)
    assert report["duplicate_records"] == report["conflicting_records"] == 1
    assert report["quality_status"] == "FAIL"


def test_conflicting_duplicate_sector():
    other = SECTOR.model_copy(deep=True)
    other.name = "IA  GLOBAL"
    other.performance["6m"] = 1
    with pytest.raises(ExtractionError, match="Conflicting duplicate"):
        validate_sectors([SECTOR, other])


def test_manifest_for_early_failure(tmp_path, monkeypatch):
    def fail(cfg):
        raise ValueError("input schema changed")
    monkeypatch.setattr(service, "load_inputs", fail)
    result = service.run(Config(input_path="x", output_dir=tmp_path))
    report = json.loads((Path(result.snapshot_dir) / "run.json").read_text())["summary"]
    assert report["quality_status"] == "FAIL" and "input schema changed" in report["errors"][0]
    assert not (tmp_path / "latest.json").exists()


def test_partial_service_writes_diagnostics_and_preserves_successful_csv(tmp_path, monkeypatch):
    cfg = Config(input_path="x", output_dir=tmp_path)
    good = run_with(fund())
    good.status = "success"
    validate_coverage(good)
    publish_result(good, cfg)
    previous = (tmp_path / "latest.json").read_bytes()
    other = URL.replace("0ze2", "mg48")
    monkeypatch.setattr(service, "load_inputs", lambda cfg: [InputFund(url=URL), InputFund(url=other)])
    monkeypatch.setattr(service, "browser_session", lambda cfg: nullcontext(None))
    monkeypatch.setattr(service, "collect_sectors", lambda *args: [SECTOR])
    def collect(ctx, rec, cfg):
        if rec.url == other:
            raise ExtractionError("fund table did not load")
        return fund("IA Missing", risk="unparseable")
    monkeypatch.setattr(service, "collect_fund", collect)
    result = service.run(cfg)
    assert result.status == "partial" and (tmp_path / "latest.json").read_bytes() == previous
    report = json.loads((Path(result.snapshot_dir) / "run.json").read_text())["summary"]
    assert (report["quality_status"], report["successful_funds"], report["partial_funds"], report["failed_funds"]) == (
        "PASS_WITH_WARNINGS", 0, 1, 1)
    assert report["missing_fund_values"]["FERisk"] == 1
    with Path(result.funds_csv).open(newline="") as handle:
        row = next(csv.DictReader(handle))
    assert list(row)[:16] == ["", "date", "fundName", "Quartile", "FERisk", "3m", "6m", "1y", "3y", "5y",
                               "url", "Hold", "Holding%", "Sector", "SectorUrl", "price"]
    assert row["FERisk"] == "" and row["5y"] == "" and row["6m"] == "0.00"
    assert row["sector_comparison_status"] == "missing_ia_sector"
    assert row["performance_date"] == "" and row["price_date"] == "01/12/2026"


def test_previous_identity_and_stale_dates(tmp_path):
    cfg = Config(input_path="x", output_dir=tmp_path)
    old = run_with(fund())
    old.status = "success"
    publish_result(old, cfg)
    updated = run_with(fund())
    updated.funds[0].isin = "GB0030938038"
    updated.funds[0].price_date = "01/01/2001"
    check_history(updated, tmp_path)
    assert "ISIN changed" in updated.errors[0]
    assert any("effective date" in message for message in summary(updated)["warnings"])
