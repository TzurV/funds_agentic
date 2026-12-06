"""Trustnet browser adapters with explicit resource ownership and bounded retries."""
from __future__ import annotations
from contextlib import contextmanager
from collections.abc import Iterator
import re
from urllib.parse import urljoin, urlsplit
from datetime import datetime
from .inputs import factsheet_key, normalized_url
from playwright.sync_api import BrowserContext, Page, TimeoutError as PWTimeout, expect, sync_playwright
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_exponential
from .models import Config, FundRecord, InputFund, SectorRecord, RunResult, FUND_PERIODS, QUARTILE_COLUMNS, SECTOR_PERIODS
from .parsing import IdentityError, cell_status, valid_isin, MISSING, ExtractionError, clean, header_map, labeled_row, number, performance, ranking
from .selectors import SECTORS_URL, SECTORS_TABLE_CONTAINER, COOKIE_ALLOW_ALL, INVESTOR_LABEL, AGREE_BUTTON
from .utils.logging_setup import setup_logger

logger = setup_logger()
class TransientSourceError(RuntimeError):
    pass

def attempts(cfg: Config) -> Retrying:
    return Retrying(stop=stop_after_attempt(cfg.retries_per_url),
        wait=wait_exponential(multiplier=0.5, max=4), reraise=True,
        retry=retry_if_exception_type((PWTimeout, TransientSourceError)))

def dismiss_consent(page: Page, *, wait: bool = False) -> None:
    cookie = page.locator(COOKIE_ALLOW_ALL)
    if wait:
        try:
            cookie.wait_for(state="visible", timeout=2000)
        except PWTimeout:
            pass
    if cookie.is_visible():
        cookie.click(timeout=10000)
    modal = page.locator("#termsAndConditions")
    if wait:
        try:
            modal.wait_for(state="visible", timeout=2000)
        except PWTimeout:
            pass
    if modal.is_visible():
        page.locator(INVESTOR_LABEL).click(timeout=10000)
        page.locator(AGREE_BUTTON).click(timeout=10000)
        modal.wait_for(state="hidden", timeout=10000)

@contextmanager
def opened_page(ctx: BrowserContext, url: str, cfg: Config) -> Iterator[Page]:
    page = ctx.new_page()
    page.set_default_timeout(cfg.nav_timeout_sec * 1000)
    try:
        response = page.goto(url, wait_until="load", timeout=cfg.nav_timeout_sec * 1000)
        if response and response.status >= 500:
            raise TransientSourceError(f"Source returned HTTP {response.status}")
        if response and response.status >= 400:
            raise ExtractionError(f"Source returned HTTP {response.status}")
        dismiss_consent(page)
        yield page
    finally:
        page.close()

@contextmanager
def browser_session(cfg: Config) -> Iterator[BrowserContext]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=cfg.headless)
        try:
            context = browser.new_context()
            try:
                for attempt in attempts(cfg):
                    with attempt, opened_page(context, "https://www.trustnet.com/", cfg) as page:
                        dismiss_consent(page, wait=True)
                yield context
            finally:
                context.close()
        finally:
            browser.close()

TABLE_ROWS = """el => Array.from(el.rows).map(r => Array.from(r.cells).flatMap(c => Array(c.colSpan || 1).fill(c.textContent.trim())))"""

def unit_tables_for_page(units, name: str, url: str) -> list[list[list[str]]]:
    identity = re.search(r"/factsheets/([^/]+)/([^/]+)", urlsplit(url).path, re.I)
    key = ":".join(identity.groups()).upper() if identity else None
    # Other share classes have explicit factsheet links. The current class is
    # rendered without a link; its identity is checked against the Citicode grid.
    tables = units.locator("table").evaluate_all(r"""(els, key) => els.map(t =>
        Array.from(t.rows).filter(r => {
            const href = r.cells[0]?.querySelector('a[href]')?.getAttribute('href');
            const match = href?.match(/\/factsheets\/([^/]+)\/([^/]+)/i);
            return !key || !match || (match[1] + ':' + match[2]).toUpperCase() === key;
        }).map(r => Array.from(r.cells).flatMap(c => Array(c.colSpan || 1).fill(c.textContent.trim()))))""", key)
    if identity:
        codes = []
        identifiers_present = False
        for rows in tables:
            for index, headers in enumerate(rows):
                labels = {clean(cell).casefold(): i for i, cell in enumerate(headers)}
                if "name" not in labels or "citicode" not in labels:
                    continue
                identifiers_present = True
                for row in rows[index+1:]:
                    if len(row) > max(labels.values()) and row[labels["citicode"]].casefold() == identity.group(2).casefold():
                        codes.append(clean(row[labels["name"]]))
        if identifiers_present and (not codes or any(value != name for value in codes)):
            raise IdentityError("Unit Citicode does not identify the requested fund")
    return tables


def grid_fields(name: str, tables: list[list[list[str]]]) -> dict[str, str]:
    """Read the exact share-class row from labeled, multi-column unit grids."""
    fields: dict[str, str] = {}
    aliases = {"mid": "mid price", "mid price": "mid price", "bid": "bid price",
               "offer": "offer price", "price": "mid price", "currency": "currency",
               "isin": "isin", "citicode": "citicode", "fe fundinfo risk score": "fe fundinfo risk score"}
    for rows in tables:
        for index, headers in enumerate(rows):
            positions = {clean(cell).casefold().rstrip(":"): i for i, cell in enumerate(headers)}
            if "name" not in positions or not (set(positions) & set(aliases)):
                continue
            name_index = positions["name"]
            matches = [row for row in rows[index+1:] if len(row) > name_index and clean(row[name_index]) == name]
            if len(matches) != 1:
                raise IdentityError("Missing or ambiguous share-class row in unit grid")
            row = matches[0]
            if len(row) != len(headers):
                raise ExtractionError("Unit grid cells do not align with labeled headers")
            date = row[positions["date"]] if "date" in positions else None
            for label, key in aliases.items():
                if label not in positions:
                    continue
                value = clean(row[positions[label]])
                if key.endswith("price") and value.casefold() not in MISSING and date and re.fullmatch(r"\d{2}/\d{2}/\d{4}", date) and "(" not in value:
                    value += f" ({date})"
                if key in fields and fields[key] != value:
                    raise (IdentityError if key in {"isin", "citicode"} else ExtractionError)(f"Conflicting {key} unit-grid fields")
                fields[key] = value
    return fields


def effective_date(value: str) -> str:
    for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(clean(value), fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    raise ExtractionError(f"Unrecognised effective date: {value!r}")


def parse_price(raw: str, currency: str | None):
    match = re.fullmatch(r"([£$€]?[\d,.]+)\s*(p|c|¢|GBP|GBX|USD|EUR)?(?:\s*\((\d{2}/\d{2}/\d{4})\))?", raw, re.I)
    if not match:
        raise ExtractionError(f"Unrecognised or undecodable price: {raw!r}")
    price, suffix, date = match.groups()
    number(price.lstrip("£$€"))
    unit = suffix or {"£": "GBP", "€": "EUR", "$": "$"}.get(price[0]) or currency
    if suffix and suffix.lower() != "p":
        price += suffix
    return price, unit, date


def parse_fund_tables(name: str, tables: list[list[list[str]]], rec: InputFund,
                      sector: str | None, sector_url: str | None,
                      unit_tables: list[list[list[str]]] | None = None) -> FundRecord:
    status = {}
    warnings = []

    def read(label, raw, parser):
        status[label] = cell_status(raw)
        if status[label] == "extracted":
            try:
                return parser(raw)
            except ExtractionError as exc:
                status[label] = "extraction_error"
                warnings.append(f"{label}: {exc}")
        elif status[label] == "missing":
            warnings.append(f"{label}: source row/cell missing or empty")
        return None

    candidate = None
    rank_rows = []
    for rows in tables:
        if not rows:
            continue
        try:
            positions = header_map(rows[0], FUND_PERIODS)
        except ExtractionError:
            continue
        row = labeled_row(rows[1:], name)
        if row is None:
            continue
        values = {p: read(p, row[i] if i < len(row) else None, number) for p, i in positions.items()}
        if candidate is not None and candidate != values:
            raise ExtractionError("Conflicting cumulative performance tables")
        candidate = values
        rank_rows.extend((r, positions) for r in rows[1:] if r and clean(r[0]).casefold().rstrip(":") == "quartile ranking")
    if candidate is None:
        raise ExtractionError("Named cumulative performance row not found")

    quartiles = {}
    for period, label in zip(FUND_PERIODS, QUARTILE_COLUMNS):
        raw_ranks = {clean(row[pos[period]]) if len(row) > pos[period] else None for row, pos in rank_rows}
        if len(raw_ranks) > 1:
            quartiles[label] = None
            status[label] = "extraction_error"
            warnings.append(f"{label}: conflicting ranking rows")
        else:
            quartiles[label] = read(label, next(iter(raw_ranks), None), ranking)
    status["Quartile"] = status["quartile_3m"]

    try:
        fields = grid_fields(name, tables if unit_tables is None else unit_tables)
    except IdentityError:
        raise
    except ExtractionError as exc:
        fields = {}
        warnings.append(str(exc))
    conflicts = set()
    aliases = {"bid": "bid price", "offer": "offer price", "mid": "mid price", "price": "mid price"}
    for rows in tables:
        for row in rows:
            if len(row) != 2:
                continue
            key = clean(row[0]).casefold().rstrip(":")
            key = aliases.get(key, key)
            if key not in {"mid price", "bid price", "offer price", "sector", "aic sector", "currency",
                           "fe fundinfo risk score", "isin", "citicode", "performance as at", "performance date"}:
                continue
            value = clean(row[1])
            if key in fields and fields[key] != value:
                if key in {"isin", "citicode"}:
                    raise IdentityError(f"Conflicting {key}: {fields[key]} and {value}")
                conflicts.add(key)
                warnings.append(f"Conflicting {key} fields")
            fields[key] = value
    for key in conflicts:
        fields.pop(key)
    isin = read("isin", fields["isin"], valid_isin) if "isin" in fields else None
    code = factsheet_key(rec.url)
    if code and cell_status(fields.get("citicode")) == "extracted" and code.split("/")[1] != fields["citicode"].upper():
        raise IdentityError(f"Requested {code}, found Citicode {fields['citicode']}")
    if rec.expected_isin and rec.expected_isin != isin:
        if isin:
            raise IdentityError(f"Expected ISIN {rec.expected_isin}, found {isin}")
        warnings.append(f"Could not confirm expected ISIN {rec.expected_isin}")

    def risk_score(value):
        risk = number(value)
        if risk is None or risk < 0 or not risk.is_integer():
            raise ExtractionError(f"Invalid risk score: {value!r}")
        return int(risk)

    risk = read("FERisk", fields.get("fe fundinfo risk score"), risk_score)
    currency = fields.get("currency") if cell_status(fields.get("currency")) == "extracted" else None
    quotes = [fields[k] for k in ("mid price", "bid price", "offer price") if k in fields]
    raw = next((q for q in quotes if cell_status(q) == "extracted"), next(iter(quotes), None))
    price, unit, date = read("price", raw, lambda v: parse_price(v, currency)) or (None, None, None)
    if raw and not date:
        date_match = re.search(r"\((\d{2}/\d{2}/\d{4})\)$", raw)
        date = date_match.group(1) if date_match else None
    if price and not unit:
        warnings.append("Price quote unit missing")
    sector_field = fields.get("sector") or fields.get("aic sector")
    if sector_field:
        sector_field = re.sub(r"\s*\(View (?:more|sector)\)\s*$", "", sector_field, flags=re.I)
    status["Sector"] = cell_status(sector or sector_field)
    if sector and sector_field and sector != sector_field or conflicts & {"sector", "aic sector"}:
        status["Sector"] = "extraction_error"
        warnings.append(f"Conflicting classification: {sector!r}, {sector_field!r}")
    sector = sector or sector_field
    if status["Sector"] in {"unavailable", "missing", "not_applicable"}:
        sector = None
    if "fe fundinfo risk score" in conflicts:
        status["FERisk"] = "extraction_error"
    if not price and conflicts & {"mid price", "bid price", "offer price"}:
        status["price"] = "extraction_error"
    date_text = fields.get("performance as at") or fields.get("performance date")
    performance_date = read("performance_date", date_text, effective_date) if date_text else None
    if date:
        date = read("price_date", date, effective_date)
    return FundRecord(name=name, url=rec.url, source_url=rec.source_url or rec.url,
        normalized_url=normalized_url(rec.url) if code else None, isin=isin, currency=currency,
        hold=rec.hold, holding_pct=rec.holding_pct, performance=candidate, sector=sector, sector_url=sector_url,
        quartile=quartiles["quartile_3m"], **quartiles, fe_risk=risk, price=price, price_unit=unit, price_date=date,
        source_date=performance_date,
        field_status=status, warnings=list(dict.fromkeys(warnings)))

def collect_fund(ctx: BrowserContext, rec: InputFund, cfg: Config) -> FundRecord:
    for attempt in attempts(cfg):
        with attempt, opened_page(ctx, rec.url, cfg) as page:
            try:
                expect(page.locator("h1").first).not_to_be_empty(timeout=cfg.nav_timeout_sec * 1000)
            except AssertionError as exc:
                raise TransientSourceError("Fund identity did not load") from exc
            if (urlsplit(page.url).hostname not in {"trustnet.com", "www.trustnet.com"}
                    or factsheet_key(rec.url) != factsheet_key(page.url)):
                raise IdentityError(f"Factsheet redirected to a different identity: {page.url}")
            name = clean(page.locator("h1").first.inner_text())
            # Both mobile and desktop tables can exist. Wait for the named row.
            page.wait_for_function("""name => Array.from(document.querySelectorAll('table')).some(t =>
                Array.from(t.rows[0]?.cells || []).some(c => /^3\\s*m/i.test(c.textContent.trim())) &&
                Array.from(t.rows).some(r => r.cells[0]?.textContent.trim() === name))""", arg=name)
            units = page.locator("section.component").filter(
                has=page.locator("h2,h3").filter(has_text=re.compile(r"^\s*Unit (?:Information|Details)\s*$")))
            incomplete = False
            for component in units.all():
                try:
                    component.locator("tbody tr").first.wait_for(state="attached", timeout=cfg.nav_timeout_sec * 1000)
                except PWTimeout:
                    incomplete = True
            tables = page.locator("table").evaluate_all("els => els.map(" + TABLE_ROWS + ")")
            # Only attribute a caption date to returns when its own table has the
            # requested fund row and cumulative-period headers.
            captions = page.locator("table caption").evaluate_all("""(els, name) => els.filter(c => {
                const rows = Array.from(c.parentElement.rows);
                return rows[0] && Array.from(rows[0].cells).some(h => /^3\\s*m/i.test(h.textContent.trim()))
                    && rows.some(r => r.cells[0]?.textContent.trim() === name);
            }).map(c => c.textContent)""", name)
            # Trustnet places the effective date in the cumulative table's
            # Performance criteria popover, often outside the table itself.
            criteria = page.locator('[data-bs-content*="Performance as at"]').evaluate_all(r"""(els, name) =>
                els.filter(el => {
                    let block = el.parentElement;
                    while (block && !block.querySelector("table")) block = block.parentElement;
                    return block && Array.from(block.querySelectorAll("table")).some(t => {
                        const header = Array.from(t.rows[0]?.cells || [], c => c.textContent.trim());
                        return ["3m", "6m", "1y", "3y", "5y"].every(p =>
                            header.some(h => h.toLowerCase().replace(/\s/g, "").replace(/\(%?\)$/, "") === p))
                            && Array.from(t.rows).some(r => r.cells[0]?.textContent.trim() === name);
                    });
                }).map(el => el.getAttribute("data-bs-content"))""", name)
            for caption in [*captions, *criteria]:
                match = re.search(r"(?:as (?:at|of)|to)\s*:?\s*(\d{2}/\d{2}/\d{4})\b", caption, re.I)
                if match:
                    tables.append([["Performance as at", match.group(1)]])
            if not any(any(row and clean(row[0]) == name for row in table) for table in tables):
                raise TransientSourceError("Trustnet fund components failed to load")
            links = page.locator('a[href*="sector="]').evaluate_all("els => els.map(e => ({name:e.textContent.trim(),url:e.getAttribute('href')}))")
            sectors = {(clean(link["name"]), urljoin(page.url, link["url"]))
                       for link in links if re.match(r"^(?:IA|IT|PN|LF|FO|Gbl ETF|ETF) ", clean(link["name"]))}
            sector, sector_url = next(iter(sectors)) if len(sectors) == 1 else (None, None)
            unit_tables = unit_tables_for_page(units, name, rec.url) if units.count() else []
            record = parse_fund_tables(name, tables, rec, sector, sector_url, unit_tables)
            if len(sectors) > 1:
                record.field_status["Sector"] = "extraction_error"
                record.warnings.append(f"Ambiguous sector links: {sorted(sectors)}")
            if incomplete or page.get_by_text("Component failed to load", exact=True).count():
                for field, state in record.field_status.items():
                    if state == "missing":
                        record.field_status[field] = "extraction_error"
                record.warnings.append("Source component failed to load")
            if (incomplete or "missing" in record.field_status.values()
                    or "Source component failed to load" in record.warnings):
                if attempt.retry_state.attempt_number < cfg.retries_per_url:
                    raise TransientSourceError("Retrying incomplete factsheet components")
            return record
    raise RuntimeError("No collection attempt was made")

def validate_sectors(rows: list[SectorRecord], total: int | None = None) -> None:
    seen = {}
    if not rows:
        raise ExtractionError("Empty sector table")
    for row in rows:
        key = clean(row.name).casefold()
        if not key.startswith("ia ") or not key[3:].strip():
            raise ExtractionError(f"Unexpected IA sector name: {row.name!r}")
        if key in seen:
            kind = "Conflicting duplicate" if seen[key].performance != row.performance else "Duplicate"
            raise ExtractionError(f"{kind} sector: {row.name}")
        seen[key] = row
    if total is not None and len(rows) != total:
        raise ExtractionError(f"Incomplete sectors: expected {total}, got {len(rows)}")

def collect_sector_page(page: Page) -> list[SectorRecord]:
    table = page.locator(SECTORS_TABLE_CONTAINER).locator("table")
    rows = table.evaluate(TABLE_ROWS)
    if not rows:
        raise ExtractionError("Sector table is empty")
    positions = header_map(rows[0], SECTOR_PERIODS)
    data = page.locator(SECTORS_TABLE_CONTAINER).locator("tbody tr").evaluate_all(
        "els => els.map(r => ({cells:Array.from(r.cells).map(c=>c.textContent.trim()),href:r.cells[0]?.querySelector('a')?.getAttribute('href')}))")
    caption = table.locator("caption").all_text_contents()
    source_date = None
    for value in caption:
        date = re.search(r"(?:as (?:at|of)|to)\s*:?\s*(\d{2}/\d{2}/\d{4})\b", value, re.I)
        if date:
            source_date = effective_date(date.group(1))
    result = []
    for row in data:
        cells = row["cells"]
        if len(cells) < 2:  # pagination or non-data footer
            continue
        result.append(SectorRecord(name=clean(cells[0]), performance=performance(cells, positions),
            source_date=source_date, source_url=urljoin(page.url, row["href"]) if row["href"] else page.url))
    return result

def collect_sectors(ctx: BrowserContext, cfg: Config, audit: RunResult | None = None) -> list[SectorRecord]:
    for attempt in attempts(cfg):
        with attempt, opened_page(ctx, SECTORS_URL, cfg) as page:
            try:
                return paginate_sectors(page, cfg, audit)
            except AssertionError as exc:
                raise TransientSourceError("Sector table did not finish loading or changing") from exc
    raise RuntimeError("No collection attempt was made")

def paginate_sectors(page: Page, cfg: Config, audit: RunResult | None = None) -> list[SectorRecord]:
    table = page.locator(SECTORS_TABLE_CONTAINER)
    first = table.locator("tbody tr td:first-child").first
    expect(first).to_have_text(re.compile(r"IA .+"), timeout=cfg.nav_timeout_sec * 1000)
    total_el = page.locator(".sectors-count").first
    total = None
    if total_el.count():
        expect(total_el).to_have_text(re.compile(r"\s*\d+\s*"))
        total = int(total_el.inner_text())
    all_rows = []
    seen_pages = set()
    current = last_seen = 1
    if audit is not None:
        audit.retrieved_sector_rows = 0
        audit.observed_sector_keys.clear()
    while True:
        rows = collect_sector_page(page)
        signature = tuple(sorted(clean(row.name).casefold() for row in rows))
        if audit is not None:
            audit.retrieved_sector_rows += len(rows)
            audit.observed_sector_keys.update(signature)
        try:
            validate_sectors(all_rows + rows)
        except ExtractionError as exc:
            if "Conflicting duplicate" in str(exc):
                if audit is not None:
                    audit.conflicting_records += 1
            elif signature in seen_pages:
                raise ExtractionError(f"Repeated sector page {current}") from exc
            raise
        seen_pages.add(signature)
        all_rows.extend(rows)
        buttons = table.locator(".set-page")
        numbers = [int(text) for text in buttons.all_text_contents() if text.strip().isdigit()]
        if not numbers:
            if total is None or len(all_rows) != total:
                raise ExtractionError("Sector pagination controls are missing")
            break
        last_seen = max(last_seen, *numbers)
        if current == last_seen and current in numbers:
            break
        if current >= 100:
            raise ExtractionError("Sector pagination exceeded safety limit")
        next_button = buttons.filter(has_text=re.compile(rf"^\s*{current + 1}\s*$"))
        if next_button.count() != 1:
            raise ExtractionError(f"Missing or ambiguous sector page {current + 1}")
        previous_names = table.locator("tbody tr td:first-child").all_text_contents()
        next_button.click(timeout=cfg.nav_timeout_sec * 1000)
        try:
            expect(table.locator("tbody tr td:first-child")).not_to_have_text(previous_names, timeout=cfg.nav_timeout_sec * 1000)
        except AssertionError as exc:
            raise TransientSourceError(f"Repeated sector page {current} after selecting {current + 1}") from exc
        expect(first).to_have_text(re.compile(r"IA .+"), timeout=cfg.nav_timeout_sec * 1000)
        current += 1
    validate_sectors(all_rows, total)
    logger.info("sectors_collected", extra={"kv": {"rows": len(all_rows), "pages": current}})
    return all_rows
