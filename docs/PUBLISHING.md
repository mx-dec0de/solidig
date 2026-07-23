# Publishing SoliDig

## Repository identity

Recommended repository name:

```text
solidig
```

Recommended GitHub description:

```text
Turn Solidity source trees into explainable complexity scores, audit-day estimates, and professional PDF reports — via CLI, API, or MCP.
```

Recommended topics:

```text
solidity smart-contracts audit security complexity static-analysis pdf-report fastapi mcp python
```

## Maintainer identity

The package metadata and license identify **mx-dec0de** as the maintainer and copyright holder, while retaining “SoliDig contributors” for future contributions.

Before publication, replace or extend the maintainer name only when you intentionally want another legal or public identity shown.

## Release checklist

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,mcp]'
pytest
ruff check .
python -m build
solidig doctor
```

Then run one real public repository scan and inspect all artifacts:

```bash
solidig scan https://github.com/Uniswap/v4-core.git \
  --source-dir src \
  --output ./release-proof
```

Confirm:

- the selected scope is correct;
- no tests, mocks, dependencies, or generated files entered unexpectedly;
- `report.pdf` opens and remains readable;
- `report.json` contains file-level contribution evidence;
- estimated price and duration use a clearly identified uncalibrated or calibrated profile;
- the disclaimer is visible;
- no local absolute paths, credentials, or private source are committed.

## Suggested first release

Tag:

```text
v0.2.0
```

Title:

```text
SoliDig 0.2.0 — Explainable Solidity audit-effort estimation
```

Position the release as a **beta heuristic estimator**, not as an audit engine or validated market-pricing oracle.

## Attribution boundary

SoliDig may be published from the maintainer’s personal account when the maintainer owns or has permission to publish the original input code and project materials. Third-party Solidity repositories used for examples or validation must not be copied into this repository unless their licenses permit redistribution.
