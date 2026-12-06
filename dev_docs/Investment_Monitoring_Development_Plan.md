# funds-agentic — Investment monitoring software development plan

**Baseline:** 6 December 2026  
**Status:** Phase 1 accepted; Phase 2 discovery proposed, pending approval in the software development thread.  
**Purpose:** Standalone handoff for the parallel software-development conversation. This is not a trading plan.
**Revision:** 6 December 2026 — investment methodology, simplicity, historical momentum and watchlist management clarified.

## 1. Context and division of responsibilities

Maintain two separate conversations within the Investment Monitoring project:

- **Investment monitoring (existing thread):** historical decisions, monthly portfolio review, weekly market stress monitoring, fund and sector comparison, liquidity planning and decisions on holdings/watchlist. Preserve the existing history. No implementation work here except identifying data defects and analytical requirements.
- **Software improvements (new thread):** requirements, discovery, architecture, implementation handoffs, tests, verification and closure. Use this document as starting context. The local coding agent implements approved changes; the planning/review thread independently evaluates outputs. User approves scope and closure. Do not conflate an implementation report with independent verification.

From now on the user supplies the **run directory** to the monitoring thread, rather than individually uploading every output. Read the manifest and relevant files within that exact run; additional datasets and source evidence can be added later. Prefer the actual Google Drive folder link or an unambiguous folder path. Never silently substitute another run.

## 2. Investment-analysis requirements driving development

The directly managed ISA sleeve historically targets medium risk (FE Risk approximately 50), with preferably no more than seven investment funds. Maintain simplicity, avoid frequent switches and recent-performance chasing, and use the monitored list as a shortlist rather than an instruction to trade. Assess consistency, downside behaviour (especially 2022), volatility, drawdown, Sharpe, costs, yield, credit exposure and diversification. The wider portfolio includes externally managed Purisima Global Total Return, historically concentrated in US large-cap technology/AI; avoid unnecessary overlap. Man Dynamic Income is not a viable purchase candidate. No new monitored candidates or holding changes are currently requested. Cash is for planned spending, not a tactical market signal; the November sale was intended to cover at least six months, superseding the earlier arbitrary 15% target. Cash and money-market funds are cash equivalents for allocation reporting, but bond funds are not cash.

### Guiding philosophy: practical momentum-informed monitoring

The owner is an experienced technical professional, not a professionally trained economist or investment analyst. He has successfully maintained a practical monitoring routine for several years, using fund momentum, sector-relative performance, and accessible financial research (major financial institutions, investment publications, Trustnet articles and podcasts). The software should improve this established process, not replace it with a conventional professional investment-management or academic economics system.

Momentum is a discovery and monitoring signal, not an automatic trading rule. Strong or improving performance can identify candidates; consistency, understandable risk, portfolio role, availability and the wider holdings determine whether they deserve monitoring or eventual purchase. Do not confuse a short-term winner with a durable improvement. Retain the existing preference for selective switching and evidence of persistent deterioration rather than reactive trades.

**Success means better-informed human decisions with less manual effort, not more metrics or more sophisticated models.** For each proposed feature, state the practical investment question, expected benefit, simplest viable approach, additional maintenance burden and how the result will be explained in plain language. Advanced optimisation, factor models, opaque composite scores and academic metrics are out of scope unless a specific practical need is demonstrated and approved. Sophisticated internal processing is acceptable if it simplifies the user's experience.

The monthly review should answer five questions: what is happening in markets and what are mainstream institutions expecting; how are holdings performing; are they fulfilling their roles; are monitored alternatives becoming convincingly better; and is there enough evidence to justify action? Default to a concise summary with detail on request. Market forecasts are uncertain inputs, not trading instructions.

### Monitoring-list discovery and maintenance

The watchlist is a central part of the methodology, not merely an input to the collector. Two established discovery routes are (1) research-led ideas from publications, podcasts, financial institutions and investment professionals, and (2) momentum-led screening of sector tables for strong or improving funds. Support both, while keeping the human in control.

Proposed workflow: discover candidates; capture source/date and reason for interest; resolve exact share class/ISIN and platform availability; compare 6m and 1y performance alongside 3y/5y consistency, calendar-year behaviour (especially 2022) and risk; evaluate portfolio role and overlap; propose monitoring additions, not trades; track subsequent results; periodically propose removal or deprioritisation of weak, duplicative, unavailable or irrelevant candidates. Prefer no more than two additions per reviewed sector unless justified. Do not force additions when no candidate is compelling. Existing policy of no new additions for the current review remains in force until the owner requests a refresh.

Possible software support includes a candidate intake record (source URL, publication date, ISIN, sector, rationale, role, status), selected-sector tables and comparisons, duplicate checks and a concise review of additions/removals. A six-month sorted table is a useful discovery tool but creates winner-selection bias; consider broader coverage and longer records rather than treating the top 25 as the whole sector. Publication recommendations must be verified against current data and portfolio relevance. No automatic watchlist changes, purchasing, selling or ranking-based trade triggers. The user approves every list change.

### Historical snapshot monitoring

Prioritise using existing dated runs before expanding source collection. Compare exact ISINs over time; show changes in rolling returns, sector-relative gaps, quartiles and FE Risk, highlighting sustained improvement or deterioration and relevant missing values. A simple table of selected past snapshots and current values may be sufficient. Rolling windows overlap: successive quartile changes are not independent observations, and changes in rolling returns are not realised interval returns. Do not infer missing historical quartile periods from the legacy three-month column. Use verified sector files where available, flag incomplete older snapshots, and avoid imputing missing metrics. Distinguish price changes from total returns, especially for distributing funds. No automated sell signal or arbitrary persistence threshold without discussion.

### Latest confirmed ISA allocation (22 November; weights may drift)

| Fund / asset | ISIN | Fraction | Role |
|---|---|---:|---|
| Fidelity Global Dividend W Inc | GB00B7778087 | 0.2089531 | Defensive global equity income |
| L&G Multi-Index 5 I Acc | GB00B8VZ3F59 | 0.2924528 | Multi-asset core |
| L&G Cash Trust I Acc | GB00B0CNHB64 | 0.0414236 | Cash equivalent |
| Royal London Global Bond Opportunities Z Inc | IE00BYTYX230 | 0.0914483 | Flexible global bond |
| Royal London Sterling Extra Yield Bond A Inc | IE0032571485 | 0.1067960 | Credit income |
| Vanguard Global Equity Income A Acc | GB00BZ82ZW98 | 0.1106425 | Global equity income |
| Artemis Short-Duration Strategic Bond I Acc | GB00BJXPPH66 | 0.1011509 | Short-duration defensive bonds |
| Explicit cash | CASH | 0.0471328 | Spending reserve |

Effective cash approximately 8.86%; direct equity funds 31.96%; multi-asset 29.25%; dedicated bonds 29.94%. These are fund-role weights, not look-through exposures. Do not use stale or rounded CSV weights as exact current holdings. Explicit cash is not a Trustnet fund. Purisima and Global Investments (up to 85% shares) pension fund are held elsewhere, not ISA constituents.

### Example of analytical need

Scottish Widows Managed Growth Fund 4 L Acc (GB00BJRSQ785) and L&G Multi-Index 5 (GB00B8VZ3F59) have similar historical returns. The supplied FT comparison reports annualised 3-year returns of 10.70% versus 10.83%, 5-year 5.84% versus 5.64%, and 3-year standard deviation 7.07% versus 7.42%. September 30 2026 reported stock/bond allocations were 39.65%/44.59% versus 56.19%/25.22%; technology 10.74% versus 14.76%; US 21.83% versus 22.34%. Performance as of November 30. Both five-star Morningstar ratings. Top-level fund-of-funds concentration is not underlying stock concentration. Verify allocation basis, dates, charges and platform share-class availability before treating them as substitutes. No switch proposed. This illustrates why performance alone is insufficient.

## 3. Phase 1 — completed reliability work

Original defects: duplicated sector pages and missing sectors; ambiguous warnings for unsupported classification universes; missing FE Risk/quartiles; insufficient share-class provenance and effective dates.

Reported implementation: repeated-page fingerprints and conflicting-record detection, required IA coverage validation, explicit comparison status, missing numeric values blank rather than zero, field-level status, ISIN and source provenance, price/performance dates, backward-compatible dated CSVs, structured run.json, last successful exports protected against failed/partial runs. Period-specific quartiles directly read from Trustnet ranking cells; legacy Quartile remains 3-month ranking. No inferred quartiles.

### Verified production baseline

Run ID `20261206T082113-b2c594fec3` (retrieved 2026-12-06 08:21:13 UTC). Windows path: `G:\My Drive\Investments\Github\funds-agentic\workspace\closure\runs\20261206T082113-b2c594fec3`. Drive folder: https://drive.google.com/drive/folders/1Bv6XUQRP7EDW3FqHXb7v4p4dxy_lxyQU

| Check | Result |
|---|---|
| Quality | PASS_WITH_WARNINGS, zero errors |
| Input | 98 references; 2 repeated references consolidated; 96 unique requests |
| Export | 96 funds; 96 unique ISINs and normalised URLs; 0 conflicting records |
| Sectors | 55 unique IA sectors, three pages reported; no missing required IA sector |
| Comparison | 74 matched, 21 outside IA universe, 1 unclassified |
| Dates | All 96 funds have price and performance dates; sector effective dates absent |
| Quartiles | Legacy vs 3m: zero discrepancies; all populated rankings valid 1–4 |
| Field statuses | No inconsistencies in checked numeric/date/identity fields |
| Holdings | All seven ISA fund ISINs present; nine Hold=True including two zero-weight external/pension records |
| Tests/source checks | 85 regression tests passed and seven representative source checks without discrepancy, per coding-agent report |
| Run duration | 463.88 seconds |

Missing fields: 3m/6m/1y returns 0; 3y 2; 5y 4; FE Risk 20; 3m/6m/1y quartiles 10 each; 3y/5y quartiles 14 each. Sector 1m/3m/6m/1y/3y/5y returns complete. run.json reports 1538 extracted, 50 unavailable and 44 missing field statuses. Sector effective dates absent for all 55. The distinction between an explicit placeholder and a missing cell is useful but does not prove why a cell is absent.

Closure decision: accepted 6 December. CSVs independently inspected through Drive, with main counts checked against run.json. Latest source code, automated tests and live source spot checks were not independently rerun. Preserve this baseline and closure evidence. Do not reopen Phase 1 merely to add new features.

## 4. Existing data contract

Fund CSV legacy columns (including unnamed CSV index): `date,fundName,Quartile,FERisk,3m,6m,1y,3y,5y,url,Hold,Holding%,Sector,SectorUrl,price`. Appended: `sector_comparison_status,isin,source_url,normalized_url,extracted_at,performance_date,price_date,currency,price_unit,field_status,quartile_3m,quartile_6m,quartile_1y,quartile_3y,quartile_5y`.

Sector CSV legacy: unnamed index, `date,sectorName,1m,3m,6m,1y,3y,5y`; appended `source_url,performance_date,extracted_at`.

`Holding%` is a fraction, not a percentage-point number. Performance columns are percentage-point values; preserve legacy return conventions and document cumulative versus annualised explicitly. Price units vary (pence, cents, etc.); never assume all GBP or all pounds. `field_status` is a JSON object in the CSV. Observed statuses include extracted, unavailable, missing; technical errors must be distinguished. Sector comparison eligibility is separate from field availability. Keep original classification and URL, exact ISIN, and dates. No artificial IA mapping for FO/IT/ETF/PN or IA Unclassified. Never substitute retrieval date for missing effective date.

`run.json` contains run metadata, output paths, status, counts, quality status, warnings/errors, field-status counts and per-fund source dates/units/warnings. Its paths currently use local Windows absolute paths; consumers reading through Drive should resolve filenames within the supplied run folder. Preserve existing columns/order/units unless migration approved.

## 5. Non-blocking backlog (proposed maintenance slice)

| ID | Issue | Proposed acceptance |
|---|---|---|
| M1 | Holding% rounded to two fractional decimals (0.2089531 becomes 0.21) | Preserve input precision, at least six decimal places, preferably full supplied precision; regression round-trip; do not change fractional units |
| M2 | Hold=True includes external/pension funds | Introduce explicit portfolio membership (ISA, External, Pension, Watchlist), ideally separate positions table to allow multiple accounts; no inferred membership from zero weight alone; explicit cash record; reconcile weights within defined rounding tolerance and flag unknown weights |
| M3 | run.json successful=74, partial=22 exactly matches IA eligibility split | Investigate; independently classify extraction completeness vs benchmark eligibility; valid non-IA retrieval should not become partial solely for lack of IA benchmark; test independently; distinguish input duplicates from output duplicates (summary duplicate_records=2 but duplicate_funds=0) |
| M4 | Duplicate workbook references | Remove repeated Fidelity Multi Asset Allocator Growth W Acc and Lazard Emerging Markets A Acc GBP references with user approval; retain collector deduplication |
| M5 | Missing FE Risk on factsheets | Discovery of alternative Trustnet pages first; verify exact share class, metric definition and effective date; no substitution of SRI or Morningstar risk for FE Risk |

M1 is high practical value. M2/M3 require agreement on semantics. Do not modify the verified collector as part of discovery. These are proposals, not approved implementation instructions.

## 6. Roadmap and sequencing

| Phase | Deliverable | Status / dependency |
|---|---|---|
| 1 | Reliable extraction and period quartiles | Closed |
| 2 | Data availability investigation | Proposed next; read-only |
| 2a | Small maintenance slice M1–M4 | Separate approval; may precede Phase 3 |
| 2b | Historical snapshot trends and watchlist workflow discovery | Very high; start with existing data, agree a small scope |
| 3 | Historical performance and risk profiles | After discovery and schema approval; prioritise simple useful metrics |
| 4 | Asset allocation | After discovery; high analytical value |
| 5 | Bond risk profiles | After discovery; important given ~30% dedicated bond exposure |
| 6 | Geographic and industry allocation | After discovery; Purisima overlap |
| 7 | Underlying holdings and portfolio aggregation | Depends on allocation basis, membership, dates and coverage |
| 8 | Alternative-source enrichment | Conditional on demonstrable gaps, access and provenance |

Prefer incremental, independently verifiable slices. No commitment to implement all metrics. The proposed priorities below supersede any earlier emphasis on comprehensive portfolio analytics. Phase labels are planning labels, not a mandatory sequence.

| Capability | Priority | Practical question |
|---|---|---|
| Historical snapshot trends and watchlist discovery/refresh | Very high | Which funds are consistently improving, deteriorating or worth monitoring? |
| Calendar-year returns, 1m/YTD and period quartiles | Very high | Is performance sustained across different market conditions? |
| Maximum drawdown | High | How badly has the fund fallen historically? |
| Asset allocation, geography and technology exposure | High | What risks are we actually taking, and are we duplicating Purisima? |
| Charges and yield | High | What does the fund cost and what income does it generate? |
| Volatility, bond duration and credit quality | Medium–high | Why do similar funds behave differently, and how defensive are bonds? |
| Sharpe ratio | Medium | Supporting risk-adjusted comparison where useful |
| Alpha, beta, advanced modelling | Low/deferred | Investigate only if a specific practical question warrants it |

Review the relative value of historical trends and candidate discovery alongside source availability before approving the next implementation slice. Avoid building a large enrichment pipeline when the existing snapshots can answer the immediate question.

## 7. Phase 2 — proposed handoff (discovery only)

**Objective:** establish actual data availability, definition, coverage and extraction complexity before implementing. Do not modify production code or schemas, add production dependencies, build a general multi-source fallback, or implement investment ranking/trading logic.

### Additional discovery questions (read-only)

- Inventory available historical run directories and legacy CSVs; identify compatible fields, dates, identity and sector coverage. Demonstrate a small, understandable trend comparison for current holdings and selected alternatives, using only reliable existing values. No production implementation.
- Investigate the simplest way to support publication-driven candidate intake and sector-table discovery. Determine whether Trustnet exposes selected-sector tables, sorting, pagination, share-class identifiers and relevant risk/return fields. Consider manual article links and manual approval as the default; do not build a news ingestion or recommendation engine without a demonstrated need.
- For each proposed metric or workflow, explain the decision it improves, likely coverage, effort and simplest presentation. Recommend a minimal first slice and explicitly list items to defer.

### Metrics to investigate

- Performance: 1m, YTD, calendar-year returns 2022–2025 and 2026 only when complete; historical total-return series if accessible. Consider matching sector calendar-year returns where available. Distinguish NAV/market price, income reinvestment, currency, rolling vs discrete periods, cumulative vs annualised. Price series alone cannot measure total returns for distributing classes.
- Risk: maximum drawdown, standard deviation/volatility, FE Risk alternative Trustnet locations, and Sharpe where readily available; alpha and beta are low priority and need not be pursued without a practical justification. Record horizon, frequency, reference index, risk-free rate or methodology if available. Do not infer unavailable proprietary metrics.
- Characteristics: ongoing charges, fund size and currency, launch date, distribution yield, income/accumulation, currency/hedging, platform availability/minimum investment where evidence exists; ratings are lower priority and distinct by provider/type.
- Composition: equity, bonds, cash, alternatives, geography (US, UK, Europe, EM), industry (technology, financials, industrials, energy), top holdings with weights, asset allocation effective dates and reporting denominator. Identify fund-level vs underlying look-through data, gross/net exposure, derivatives and unclassified residuals.
- Bonds: modified/effective duration, credit quality and rating distribution, investment grade, below investment grade, unrated, government/corporate/securitised exposure, yield to maturity, distribution yield. Distinguish duration definitions and yield definitions; unrated is not automatically below investment grade.

### Representative sample

Use exact ISIN from verified CSV: seven ISA funds listed in section 2, Scottish Widows Managed Growth 4, Purisima Global Total Return, PIMCO Diversified Income Duration Hedged, AVI Global Trust and Vanguard Global Small-Cap Index (12 funds). Include an additional ETF/offshore/pension sample only if needed to demonstrate different source behaviour; label any extension. Do not silently use a different share class.

### Discovery method and deliverables

For each metric and sample, record source page/table and URL, observed value or explicit reason unavailable, exact identity, definition/units/horizon, effective date (or missing), fund vs share-class scope, coverage count, navigation/dynamic interaction, access constraints, estimated complexity and representative evidence. Prioritise Trustnet; evaluate manager factsheets or other providers only for valuable gaps. Respect access restrictions and terms; no bypass. Do not assume similar labels across providers are equivalent. Report sample findings as sample findings, not guaranteed full-list coverage.

Deliver a matrix with columns: metric | source | sample coverage (n/N, applicable denominator) | definition/units/horizon | effective date | extraction complexity | limitations. Include example values and URLs, gaps, proposed schema and file organisation, recommended implementation slices, relative effort, dependencies and questions. Review and approve before implementation.

## 8. Proposed future run-directory contract and data organisation

Keep the current run folder as the unit of handoff. Suggested additions below are not existing files or approved schema changes. Use a manifest (extend run.json or a versioned companion) declaring run ID, schema version, requested datasets, relative file paths, source/provider, extraction timestamps, effective dates/coverage, status and optional checksums. Preserve raw values and evidence references. Do not overwrite successful historical runs; identify failed/partial dataset independently. Support optional datasets so current monitoring works without them. If profiles are reused from an older run, record provenance and age explicitly rather than pretending they were retrieved today.

| Dataset | Content | Proposed cadence |
|---|---|---|
| YYYYMMDD_funds.csv | Existing returns, prices, quartiles, FE Risk | Every performance run |
| YYYYMMDD_sectors.csv | Existing IA sector returns | Every performance run |
| run.json | Existing quality summary; proposed manifest extensions | Every run |
| YYYYMMDD_fund_profiles.csv | OCF, size, yield, risk metrics, identity metadata | Monthly or source update |
| YYYYMMDD_calendar_returns.csv | Discrete annual returns (funds and sectors where supported) | Monthly; completed years cacheable |
| YYYYMMDD_asset_allocation.csv | Asset, geographic and industry exposures, or separate tables if justified | Monthly/source update |
| YYYYMMDD_bond_profiles.csv | Duration, credit risk, yield | Monthly/source update |
| YYYYMMDD_fund_holdings.csv | Underlying holdings and weights | Monthly/quarterly/source update |
| YYYYMMDD_positions.csv | Proposed account membership, precise weights, explicit cash | User-supplied valuation update |

Prefer long format for variable categories and underlying holdings. Example proposed allocation columns: `isin,allocation_type,category,weight_pct,allocation_basis,as_of_date,source_url,extracted_at,field_status`. Include source-specific category and normalised category if mapping is justified; never silently fill unknown exposures. For metrics use consistent canonical names and units with source definitions; for multi-source values preserve original and selected value plus selection rationale, dates and conflict status. Reuse existing field status approach where practical. Avoid needless wide tables or duplicating data merely for completeness.

## 9. Analysis consumer requirements

When reviewing a run: check quality and manifest; reconcile counts, identities and sectors; select ISA positions by explicit membership (until implemented, use confirmed positive ISA weights and separately supplied cash); compare historical snapshots by exact share class; highlight missing/stale fields; compare fund and sector periods on a consistent basis; separate source evidence from inference. Weighted FE Risk is only a rough diagnostic, not portfolio volatility; actual risk requires correlations and appropriate history. Current-weight historical returns are illustrative, not realised portfolio returns; income distributions and changing weights matter. Do not fabricate sector effective dates or precise look-through exposures from incomplete allocations. Report coverage and residuals. Distinguish cash-equivalent from credit funds and top-level holdings from look-through concentration. Avoid counting nested assets twice. Treat geopolitical/market forecasts as uncertain and verify current sources at review time. Review monitored alternatives only against their intended role, not a single performance ranking. Keep the user-facing report concise and understandable; explain the practical meaning of each risk metric when it affects a decision. Show meaningful changes since the previous run and longer-term trends where reliable; do not overwhelm the report with every collected metric. Keep discovery, monitoring-list approval and investment actions separate.

## 10. Engineering and closure workflow

Use a planning thread and implementation thread(s), with a written handoff per slice. Before implementation inspect current repository, tests and data contract; identify already implemented functionality, propose minimal changes and obtain approval for schema changes. Keep dependencies and refactoring proportionate. Use saved HTML fixtures where appropriate and bounded retries, explicit missingness, page fingerprints, identity validation, reproducible tests and stable outputs. Do not expose secrets or credentials in fixtures/logs.

Each implementation report should list changed files, approved scope, tests and commands/results, production/sample run paths, schema changes, known limitations and discrepancies. Independent review checks actual artifacts, compares against verified baseline, checks representative values and dates, and distinguishes reported tests from independently rerun tests. Full-list verification is required for changes affecting core extraction. For optional enrichment, validate applicable coverage and preserve core outputs even if optional sources fail. Never claim closure from test counts alone. User approves closure before the next slice.

## 11. Immediate next action

Start a new software-improvements thread with this document. Confirm the baseline and discuss the revised philosophy, practical priorities, historical snapshot opportunities and watchlist workflow. Challenge the roadmap and agree the smallest useful discovery scope before commissioning Phase 2 as a read-only investigation. Decide separately whether to approve the small maintenance slice. Do not implement or issue a final coding handoff during the initial discussion. Keep the existing investment-monitoring conversation and weekly Market Stress Watch independent. No portfolio trades, watchlist additions or changes to automation are authorised by this document.

## 12. Reference evidence

- 6 December production folder and run.json (link in section 3); dated funds/sectors CSVs.
- Coding-agent completion report, 6 December 2026; extraction log `workspace/closure-rerun-extraction.log` and source spot-check evidence `workspace/closure-spot-check-source.json` reported by agent, not independently inspected in closure review.
- FT Fund Comparison Tool PDF supplied 5 December 2026, pages 1–3; performance as of 30 November, composition as of 30 September.
- Investment monitoring thread: 22 November confirmed weights, 5 December monthly review, 6 December verification and closure discussion.

This is a handoff and proposed roadmap, not a representation that the latest local implementation has been inspected or that future source fields are available.
