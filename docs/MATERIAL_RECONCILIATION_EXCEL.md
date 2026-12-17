# Material Reconciliation Excel reporting acceptance

Review date: 17 December 2026. Workspace: `microcom-reconciliation`.
Branch: `feature/material-reconciliation-excel`. HEAD/baseline: `593e2d0`.
No commit, push, deployment, service operation, production database connection,
or access to the paused `microcom` checkout was performed.

## Initial review and corrections

The manual implementation correctly selected the latest revision using a
correlated subquery, reused the request/material movement evidence, kept original
classification through `request_extras(req)[:2]`, and excluded historical outcome
columns from interactive totals. It did not use the reconciliation snapshot's
misnamed `issued_quantity` as physical evidence. Those choices are preserved.

Corrections made within reporting:

- Validate reconciliation item ownership and membership in the selected request,
  outcome, positive quantity, snapshot shape, material code and historical unit.
  A malformed line invalidates verified allocations for that revision's request.
- Bound reconciliation lines to four times the configured detail limit, plus a
  sentinel row, before evaluating the projected line query. Output rows also
  reserve the existing shared detail budget. Actor loads project only names and
  required revision fields. Normal populated reconciliation loading takes two
  queries, independent of request count; empty cohorts take none.
- Return `FULLY_RETURNED` with zero unreconciled quantity when valid OUT and RETURN
  totals balance without a declaration. This does not invent verified outcomes.
- Missing OUT evidence leaves issued/net quantities blank. Invalid physical
  evidence is inconsistent. Retained quantities require a verified declaration;
  an unreconciled issuance is not classified as retained.
- Missing declarations for a material in an existing revision leave recorded
  outcomes blank. Omitted zero outcomes within a declaration remain real zeros.
- Preserve historical allocations when evidence is stale or inconsistent, while
  leaving verified outcomes and unresolved quantities blank. Different historical
  units within one outcome are displayed as labelled text, never added into one
  numeric quantity. Historical quantities never enter interactive totals.
- Export precision beyond Excel's 15 significant digits as literal text, following
  the existing `exact_number` convention. Reject text exceeding 32,767 characters
  before openpyxl can truncate it. All outcome text is literal, including reasons
  that begin with `=`. The endpoint sanitizes the whole workbook before adding
  trusted visibility formulas.
- Use a PostgreSQL read-only REPEATABLE READ transaction for the endpoint's data
  reads, budgets, related-object loading, and rendering. An already active
  REPEATABLE READ/SERIALIZABLE transaction can be reused; an active READ COMMITTED
  transaction returns 503 because it cannot safely be upgraded after prior reads.
  The endpoint opts out of ATOMIC_REQUESTS. SQLite is a test backend here; its
  concurrency behavior is not claimed to provide the PostgreSQL snapshot contract.
- Keep the original table names `MicrocomDetail1` through `MicrocomDetail6` and add
  `MicrocomDetail7`. Six tables appear without financial access; the bookkeeping
  fixture has seven. Existing dashboards, graphs and financial calculations are
  preserved.
- Put request number, material code, material name and current unit first and
  freeze them at E5. There are 28 evidence columns plus the hidden visibility
  helper. The extra historical-unit column makes recorded quantities interpretable.
  A3 landscape printing uses two pages across with identifiers and headers repeated.
- Translate all new labels, messages and statuses. Preserve the existing French
  worksheet name `Régularisation du matériel` and all previously compiled
  translations. The PO has no duplicate context/message keys; the MO was recompiled
  and checked against the previous catalogue for missing/changed existing strings.

The implementation does not change request classification, stock deduction or
return services, workflow approvals, BC/BS issuance, invoicing, BR/EAR, adjustment
logic, client/site attribution, models or migration files.

## Isolation and validation

All executed Django commands explicitly use `config.test_stock_review_settings`.
That file does not import production settings or `.env`, has only an in-memory
SQLite database, and disables migrations. The test runner synchronizes synthetic
tables, applies no migrations and destroys the ephemeral test database afterward.

An existing expression index uses the PostgreSQL function `inv_as_state_key`, so
the initial SQLite run failed before executing tests. The isolated test runner
registers a deterministic SQLite state-key function to permit schema creation.
It does not emulate PostgreSQL triggers, numbering, locks, or financial guards.
No production behavior or constraint was removed to accommodate SQLite.

Final test counts, commands, skips and sample inspection results are recorded in
`local_artifacts/validation_results.txt` and the local test logs. The dedicated
outcome tests cover mixed outcomes, latest revisions, stale returns, missing and
invalid movement evidence, fully returned material, duplicate lines, ownership,
material identity, malformed snapshots, unit changes, unknown values, filters,
authorization, bounded queries/loading, precision, budgets, literal text, read-only
state preservation, localization, snapshot control, and workbook round trips.
Existing interactive tests also inspect raw OOXML tables and formula contracts.

Reproduce the combined regression suite in PowerShell:

```powershell
$env:GENERATE_OUTCOME_SAMPLES = '1'
.venv\Scripts\python.exe manage.py test requests_app.test_stock_report_outcomes requests_app.test_stock_export_offline requests_app.test_stock_report_interactive requests_app.test_stock_report_analytics requests_app.test_stock_report_reconciliation requests_app.test_stock_report_operational requests_app.test_stock_report_inventory requests_app.test_stock_report_entries requests_app.test_stock_report_foundations requests_app.test_stock_bookkeeping_offline --settings=config.test_stock_review_settings --noinput --verbosity=2
```

Samples are synthetic and ignored by Git:

- `local_artifacts/material_reconciliation_en.xlsx`
- `local_artifacts/material_reconciliation_fr.xlsx`

Each contains mixed CLIENT/MICROCOM/RETAINED/RETURNED allocations, unreconciled
issuance, subsequent-return staleness, fully returned material, retained testing
material, and `m`/`pcs` units. Saved workbooks are inspected with openpyxl and raw
OOXML: 12 sheets, six tables, seven charts, no external links or VBA, and only
trusted SUBTOTAL/SUMIFS formulas. Approximate cell-layout previews were inspected;
they do not establish native Excel recalculation, pagination or repair behavior.

## PostgreSQL acceptance requirements — not executed

Use a dedicated disposable local PostgreSQL cluster and synthetic data only.
Create standalone acceptance settings with explicit loopback host, an isolated
port, a uniquely prefixed test database, no production credentials, no `.env`, and
no import of `config.settings`. Verify host, port, database name and cluster data
directory against an allowlist before running tests. Never reuse an application
database. Existing migration/trigger installation for this future disposable
acceptance environment is separate from this migration-free implementation task.

Required acceptance work:

1. Install the existing schema and guards in that disposable environment. Run
   `requests_app.test_stock_report_foundations_postgresql`,
   `requests_app.test_stock_export_postgresql`,
   `requests_app.test_stock_bookkeeping_postgresql`, and
   `requests_app.test_material_outcomes`, plus the reporting regression modules.
   The receipt test
   `ReconciliationExportTests.test_verified_return_receipt_references_and_bad_links`
   is skipped on SQLite: it exercises a data-modifying CTE, clock_timestamp,
   receipt sequence allocation and append-only guards. Do not emulate these SQL
   behaviors to claim a PostgreSQL pass.
2. Existing endpoint tests using Django TestCase need an enclosing REPEATABLE READ
   connection, or a TransactionTestCase harness whose fixtures are committed
   before calling the endpoint. Default READ COMMITTED TestCase transactions are
   intentionally rejected with 503. Preserve their data, permission and budget
   assertions. Direct HTTP snapshot tests must use TransactionTestCase and allow
   BEGIN/SET TRANSACTION/COMMIT controls alongside SELECT-only application reads.
3. With two independent connections and explicit synchronization barriers, pause
   export after OUT/RETURN reads; commit another physical return or a newer
   reconciliation revision on the writer connection. Verify the paused export
   contains one coherent earlier snapshot and the next export contains the newer
   state, with stale allocations excluded. Repeat around revision/line loading,
   including a new material issuance and filter/budget boundaries.
4. Exercise the normal HTTP path with ATOMIC_REQUESTS enabled and disabled. Check
   the non-atomic marker, repeatable/read-only settings, independent READ COMMITTED
   rejection, and safe nested repeatable/serializable reads. Attempt a write inside
   an owned reporting transaction in a dedicated test and confirm PostgreSQL
   rejects it; verify transaction state is restored on success and exceptions.
5. Verify no export creates or alters request classifications, approval records,
   material balances, movements, reconciliation/receipt history, BC/BS references,
   invoice lines, BR/EAR documents or adjusted statements. Include nonempty frozen
   financial fixtures and preserve permission-based financial visibility.
6. Run physical return/reconciliation concurrency tests with the actual stock and
   reconciliation services and guards. Check latest revision uniqueness, receipt
   numbering and repeated-return detection; keep all guards enabled.
7. Open both samples in desktop Excel: no repair prompt, correct translated table
   headers, filters, frozen identifiers, compatible-unit totals and preserved
   charts. Filter rows and manually hide them, recalculate (F9), and verify visible
   totals change while exported baselines remain fixed. Confirm historical
   allocations do not enter verified totals. Save/reopen and inspect OOXML again.
   Check first/continuation printed pages and long reasons at the chosen scaling.

## Remaining limits

- This is the latest available snapshot at export start, not an as-of historical
  reconstruction for the selected Date Needed filter. Later commits appear in the
  next export. Current catalogue units are the only physical movement unit source;
  no historical physical-unit conversion can be inferred.
- Snapshot code/unit mismatch conservatively excludes verification, including
  legitimate later catalogue code/unit edits. Recorded allocations stay visible.
- CLIENT-installed has no structured client/site attribution in the current model.
  No attribution is guessed and no relationship or migration was added.
- Exact numeric text is excluded from interactive numeric totals, as explained in
  the workbook. Formula recalculation and desktop Excel print layout require the
  native acceptance checks above.
- PostgreSQL MVCC, locks, append-only guards, nonempty financial integration and
  native Excel acceptance remain unvalidated locally. SQLite passing results do
  not replace those checks. No migrations are required by these code changes.

## Changed files

Existing files: `.gitignore`, `config/test_stock_review_settings.py`,
`locale/fr/LC_MESSAGES/django.po`, `locale/fr/LC_MESSAGES/django.mo`,
`requests_app/stock_report_export.py`, `requests_app/stock_report_interactive.py`,
`requests_app/views.py`, `requests_app/test_stock_export_offline.py`,
`requests_app/test_stock_report_analytics.py`,
`requests_app/test_stock_report_entries.py`,
`requests_app/test_stock_report_foundations.py`,
`requests_app/test_stock_report_interactive.py`,
`requests_app/test_stock_report_inventory.py`,
`requests_app/test_stock_report_reconciliation.py`.

New files: `config/stock_report_sqlite_runner.py`,
`requests_app/stock_report_outcomes.py`,
`requests_app/test_stock_report_outcomes.py`, and this document.
The new outcomes module and several edits were already present at task start;
the final diff includes those authorized manual changes. Sample workbooks, test
logs and local inspection/translation scripts are ignored artifacts.
