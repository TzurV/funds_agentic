# Funds Agentic - local Windows CLI

Collect Trustnet fund and IA sector performance into validated CSV snapshots. The application uses ordinary typed Python functions, Pydantic, pandas, and Playwright. It does not require LangGraph or create Parquet files.

## Set up this computer

Install Python **3.12** with the Windows Python launcher. Check it with `py -3.12 --version`.

Open a terminal in the Google Drive project folder and run:

```bat
setup.bat
run.bat --check
```

Setup creates an isolated Poetry tooling environment, a separate application virtual environment, and the matching Chromium installation under `runtime/<computer-id>/`. Poetry 2.2.1 synchronizes application dependencies from `poetry.lock`; ordinary runs do not install or upgrade dependencies. Existing `.venv` and historical exports are left intact.

Run `setup.bat` again explicitly after the dependency lock, Python installation, or project location changes. Python itself must be installed locally. A virtual environment copied from another computer is not portable.

## Configure shared inputs and outputs

Edit `configuration/settings.toml`. Its `shared_root` is relative to that file. The default layout expects:

```text
Investments/
    Github/funds-agentic/configuration/settings.toml
    Holdings/AllHoldings_Updated.xlsx
    scraper/
```

Input and output paths, including relative CLI overrides, resolve against `shared_root`. Absolute paths are accepted. No drive letter or Windows username is hardcoded.

Optional per-computer overrides belong in `configuration/machines/<computer-id>.local.toml`, which is excluded from Git. They can override `shared_root` and `[scraper]` settings. The computer ID defaults to the lowercase Windows hostname. Set `FUNDS_COMPUTER_ID` consistently before both setup and running if a different ID is needed.

The default Excel reader uses headers on row 3. Named URL, Hold, and Holding% columns are preferred. The existing F/G/H layout remains supported with an explicit warning; disable that fallback using `--no-legacy-columns`. Invalid overrides, conflicting duplicate funds, and unusable input fail clearly. Workbooks are read without being modified.

## Run

```bat
run.bat
run.bat --check
run.bat --output "Github/funds-agentic/workspace/verification"
run.bat --limit 5 --output "Github/funds-agentic/workspace/sample"
run.bat --no-headless
```

`--check` validates configuration and reads inputs without opening a browser or writing exports. `--limit` is always a verification run: it saves its own snapshot but never replaces compatibility exports or `latest.json`.

The launcher works from a different current directory as well:

```bat
"G:\My Drive\Investments\Github\funds-agentic\run.bat" --check
```

The example path can differ on each computer.

Supported overrides include `--config`, `--input`, `--gsheet-url`, `--gdrive-id`, `--output`, `--sheet`, `--row-start`, `--col-url`, `--col-hold`, `--col-holding`, `--retries-per-url`, `--nav-timeout`, `--headless`, and `--no-headless`. Retry count means total attempts. Obsolete LangGraph visualization flags have been removed.

### Google Sheets

Share the spreadsheet with a service account and set either `GOOGLE_APPLICATION_CREDENTIALS` to its credential-file path or `GOOGLE_SERVICE_ACCOUNT_JSON` to its JSON credentials. Keep credentials out of Git. Select the source with `--gsheet-url` or `--gdrive-id`; this replaces the configured Excel source. Google Sheets header row offsets match the Excel behavior.

### Results and failure behavior

A complete validated run publishes:

- `YYYYMMDD_funds.csv` and `YYYYMMDD_sectors.csv`, keeping the legacy columns first, with the CSV index and two-decimal numeric formatting.
- A unique directory under `runs/<run-id>/` containing both CSVs and `run.json` diagnostic metadata.
- `latest.json`, identifying the coherent successful snapshot. Resolve its CSV filenames relative to its `snapshot` directory.

Partial and failed collections are marked explicitly and do not replace the last successful compatibility exports or latest pointer. Source-provided missing returns retain their correct periods. Price dates are recorded separately from performance source dates; unavailable performance dates stay unknown.

The `price` column uses an explicitly labeled mid quote where available, otherwise bid and then offer, selected from the exact share-class row. Factsheet links and the Citicode identifier distinguish classes with identical names. Unit grids and merged bid/offer cells are supported even when they are inside hidden tabs. Price units and dates are retained in diagnostic metadata.

The legacy `Quartile` column reads the **3-month** cell of Trustnet's Cumulative Performance quartile row by header. Some factsheets have a leading 1-month column. Trustnet supplies separate rankings for other periods when available. The funds CSV also appends `quartile_3m`, `quartile_6m`, `quartile_1y`, `quartile_3y`, and `quartile_5y` from the corresponding Trustnet ranking cells. Each period has its own field status. `Quartile` and `quartile_3m` share the same source cell. The factsheet's performance criteria can specify the main unit within the sector as the basis for ranking.

Returns are cumulative percentages as supplied by Trustnet. Blank numeric cells represent absent values. Prices retain the legacy quote format. A pence quote such as `122.0200p` exports as `122.0200` with `price_unit=p`. Other explicit suffixes remain in the price text. No currency or unit conversion is applied.

The funds CSV appends `sector_comparison_status`, `isin`, `source_url`, `normalized_url`, `extracted_at`, `performance_date`, `price_date`, `currency`, `price_unit`, and `field_status`. The sectors CSV appends `source_url`, `performance_date`, and `extracted_at`. `extracted_at` is timezone-aware. Effective dates use `DD/MM/YYYY` when the source identifies the relevant period or quote date. Fund performance dates may appear in the Cumulative Performance criteria tooltip. A date more than 31 days old, or a future date, raises a review warning for fund data.

Comparison statuses are `matched`, `unclassified`, `outside_ia_universe`, `missing_ia_sector`, `missing_classification`, and `extraction_error`. `field_status` is a JSON object in the CSV. It uses `extracted`, `unavailable` for source placeholders such as dashes or N/A, `not_applicable` for explicit source labels, `missing` for absent or empty cells, and `extraction_error` for invalid or failed fields. Trustnet can show dash placeholders across all quartile periods, including for an IA-classified fund. Some factsheets omit the risk score even when another Trustnet page displays a score.

An optional input `ISIN` header lets you supply the expected share class. The collector validates the ISIN checksum and checks the requested factsheet identity against the destination and any available source Citicode. The latest successful snapshot supplies historical identity and classification checks. Tracking parameters and fragments are ignored when detecting duplicate input URLs. Conflicting references to the same share class are reported for review.

CSV publication stages a run, keeps previous compatibility exports for recovery, and replaces each file individually. Two separate legacy files are not an atomic transaction: `latest.json` and its immutable snapshot identify the complete dataset. Failed alias publication attempts are rolled back where the filesystem allows recovery. Old run directories are not deleted automatically.

Exit code **0** indicates a successful run or input check, **2** indicates a partial or verification run, and **1** indicates failure. Optional-field warnings can accompany a publishable run. Missing fund or required IA sector coverage and structural performance gaps prevent the dated aliases and latest pointer from advancing. Expected classification and source limitations appear in the informational counts.

The `summary` object in each run's `run.json` reports fund outcomes, identity and sector counts, comparison statuses, missing values, and warning and error details. `PASS` means no material issues or unexpected warnings were found. `PASS_WITH_WARNINGS` indicates unexpected limitations or a verification subset. `FAIL` indicates material integrity or publication problems. The console prints the same counts and the snapshot location.

Collection is sequential. Trustnet component or navigation failures are retried with bounded backoff; structural parsing errors are reported rather than guessed. Run duration depends on the number of funds and source responsiveness.

An output lock prevents concurrent writers using the same visible output folder. If a process is forcibly terminated, inspect `.funds-agentic.lock` before manually removing it. Google Drive synchronization does not provide reliable locking across computers: run on one computer at a time and allow synchronization to finish before switching.

## Tests

```bat
run.bat --test -q
```

Regression checks cover missing return cells, table formatting, input offsets, URL validation, pagination, source totals, resource cleanup, CSV schema, and interrupted publication. They use local fixtures or mocks and do not scrape the live website.

## Another Windows computer

1. Sync the project, configuration, and required input workbook to Google Drive; make required files available offline.
2. Install Python 3.12 with its launcher.
3. Run `setup.bat` there to build that computer's own environment and browser installation.
4. Run `run.bat --check` and a verification run in a separate output directory.
5. Check the results before using normal output paths.

Runtime directories are stored in Drive but excluded from Git. Each computer uses only its own runtime. Other-computer portability must be verified on that computer; local tests alone do not establish it.

See [the approved modernization plan](LOCAL_CLI_MODERNIZATION_PLAN.md) for scope and future options. Cloud hosting and ChatGPT tools remain future work.
