# Report format

Every scan creates an immutable run directory. The run ID combines UTC time and source identity so repeated scans do not overwrite one another.

```text
solidig-runs/<run-id>/
├── report.pdf
├── report.json
├── summary.md
├── solidig.resolved.toml
└── manifest.json
```

## `report.pdf`

The publication-facing artifact:

- executive summary and disclaimer;
- scope and provenance;
- complexity dimensions;
- auditor-day, calendar-day, and price ranges;
- overengineering, concentration, coupling, reviewability, and change-risk signals;
- folder hierarchy;
- every scoped file;
- highest-effort functions;
- methodology and profile identity.

The PDF is a planning report, not a vulnerability report or commercial quotation.

## `report.json`

The canonical complete result. It contains:

- `schema_version` and tool version;
- target and source hash;
- profile identity;
- exact scope and exclusions;
- project totals and dimensions;
- estimation values and calibration warning;
- heuristic signals and evidence;
- folder aggregates;
- every file, function, metric count, contribution, and explanation;
- parser warnings.

Automations should consume this file instead of scraping the PDF or Markdown.

## `summary.md`

A compact human-readable result suitable for pull requests, tickets, or release evidence.

## `solidig.resolved.toml`

The complete configuration used by the run after defaults and overrides were resolved. This is the reproducibility record for scoring and estimation.

## `manifest.json`

Provenance and artifact inventory, including source identity and generated files.

## Compatibility rule

Consumers should check `schema_version` before relying on field layout. Profile version and schema version are independent:

- profile version changes when scoring/calibration semantics change;
- schema version changes when machine-readable structure changes.
