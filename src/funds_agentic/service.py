"""Ordinary typed functions compose the collection and publishing workflow."""
from __future__ import annotations
import time
from pathlib import Path
from pydantic import ValidationError
from .collection import browser_session, collect_fund, collect_sectors
from .inputs import load_inputs
from .models import Config, RunMeta, RunResult
from .parsing import IdentityError
from .publishing import output_lock, publish_result, write_manifest
from .quality import check_history, summary, validate_coverage
from .utils.logging_setup import setup_logger

logger = setup_logger()


def run(cfg: Config) -> RunResult:
    result = RunResult(meta=RunMeta.now())
    started = time.monotonic()
    try:
        with output_lock(cfg.output_dir):
            records = load_inputs(cfg)
            if cfg.limit:
                records = records[:cfg.limit]
                result.warnings.append("Verification subset: compatibility exports will not be published")
            result.requested = len(records)
            result.duplicate_input_urls = [url for r in records for url in r.duplicate_urls]
            if result.duplicate_input_urls:
                result.warnings.append(f"Duplicate input references: {len(result.duplicate_input_urls)}")
            with browser_session(cfg) as context:
                try:
                    result.sectors = collect_sectors(context, cfg, result)
                except Exception as exc:
                    result.errors.append(f"Sector collection failed: {exc}")
                for rec in records:
                    try:
                        result.funds.append(collect_fund(context, rec, cfg))
                    except (IdentityError, ValidationError) as exc:
                        result.errors.append(f"{rec.url}: {exc}")
                    except Exception as exc:
                        result.warnings.append(f"Fund collection failed for {rec.url}: {exc}")
            validate_coverage(result)
            check_history(result, cfg.output_dir)
            partial = (cfg.limit or result.requested != len(result.funds) or result.missing_ia_sectors
                       or any(f.sector_comparison_status in {"extraction_error", "missing_classification"}
                              or any(f.field_status.get(period) in {"missing", "extraction_error"}
                                     for period in f.performance)
                              for f in result.funds))
            result.status = "failed" if result.errors else "partial" if partial else "success"
            result.duration_sec = round(time.monotonic() - started, 2)
            publish_result(result, cfg)
    except Exception as exc:
        result.status = "failed"
        result.errors.append(f"{type(exc).__name__}: {exc}")
        if "Conflicting duplicate fund URL" in str(exc):
            result.conflicting_records += 1
        result.duration_sec = round(time.monotonic() - started, 2)
        try:
            # A new run ID is safe even if input, lock acquisition or CSV staging failed.
            path = Path(result.snapshot_dir) if result.snapshot_dir else cfg.output_dir / "runs" / result.meta.run_id
            path.mkdir(parents=True, exist_ok=True)
            result.snapshot_dir = str(path)
            write_manifest(result)
        except OSError as write_error:
            result.errors.append(f"Cannot save run summary: {write_error}")
    report = summary(result)
    for message in result.errors:
        logger.error(message)
    for message in result.warnings:
        logger.warning(message)
    if any(f.warnings for f in result.funds):
        logger.warning("Fund field warnings are detailed in run.json")
    logger.info("run_finished", extra={"kv": {"quality": report["quality_status"], "status": result.status,
        "matched": report["matched_funds"], "outside_ia": report["outside_ia_universe"],
        "unclassified": report["unclassified"], "fields": report["field_status_counts"],
        "snapshot": result.snapshot_dir}})
    return result
