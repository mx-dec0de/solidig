# SoliDig

**Explainable Solidity complexity and audit-effort estimation.**

SoliDig turns a Solidity source tree into a transparent review-effort model. Core scoring does not require Forge, solc, Slither, or project code execution. It counts concrete language and architecture features, applies an editable weight profile, explains every contribution, estimates auditor-days and price ranges, and produces a professional PDF plus complete JSON.

It does not claim to find vulnerabilities and it is not a substitute for a security audit.

## Why it exists

Audit scope is often priced from line counts and intuition. That ignores the difference between a flat token contract and a smaller system built around callbacks, loops, proxy-style indirection, delegate calls, dense state transitions, and assembly. SoliDig keeps the estimate inspectable:

```text
metric count × configured weight = contribution
contributions grouped by dimension = file/project score
project score ÷ calibrated points per auditor-day = effort range
```

The default profile preserves the useful core of the original Dissolvent prototype—such as `if = 10`, `for = 25`, `delegatecall = 100`, and `assembly = 100`—while separating volume, control flow, state/data, interactions, architecture, and reviewability.

## Output

Each scan creates one immutable run directory:

```text
solidig-runs/<timestamp>-<source-hash>/
├── report.pdf             # executive summary, folders, every file, methodology
├── report.json            # canonical complete machine-readable result
├── summary.md             # short human-readable overview
├── solidig.resolved.toml  # exact profile used for the run
└── manifest.json          # provenance and artifact list
```

## Install

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
solidig doctor
```

MCP support is optional:

```bash
python -m pip install -e ".[mcp]"
```

## First scan

Local project:

```bash
solidig init
solidig scan /path/to/project --output ./solidig-runs
```

Foundry-style source directory override:

```bash
solidig scan /path/to/project \
  --source-dir src \
  --output ./solidig-runs
```

Git repository, including submodules:

```bash
solidig scan https://github.com/Uniswap/v4-core.git \
  --source-dir src \
  --output ./solidig-runs
```

Inspect a run:

```bash
solidig inspect ./solidig-runs/<run-id>
solidig explain ./solidig-runs/<run-id> src/PoolManager.sol
```

## Configuration

`solidig init` writes the complete, editable `solidig.toml`. Pass it with `--config` when scanning.

The settings most likely to be changed before a quote are visible here:

```toml
[defaults]
output_dir = "solidig-runs"
source_dirs = ["src", "contracts"]
include_tests = false
generate_pdf = true
generate_markdown = true

[estimation]
# Complexity throughput. Lower = more auditor-days; higher = fewer.
points_per_auditor_day = 1800.0

# Hard floor for small engagements.
minimum_days = 1.0

# Lower and upper effort-range multipliers.
lower_multiplier = 0.80
upper_multiplier = 1.35

# Extra uncertainty added to the upper bound.
contingency_percent = 20.0

# Commercial price. Does not alter complexity or duration.
daily_rate = 1500.0
currency = "USD"

# Converts auditor-days to approximate calendar days only.
team_size = 1

[weights.control_flow]
if = 10
for = 25
while = 20
try_catch = 50

[weights.interaction]
delegatecall = 100
assembly = 100
create2 = 150
```

The relationship is explicit:

```text
base auditor-days = complexity points / points_per_auditor_day
lower auditor-days = max(minimum_days, base × lower_multiplier)
upper auditor-days = max(lower, base × upper_multiplier × (1 + contingency_percent / 100))
price range = auditor-day range × daily_rate
calendar range = auditor-day range / team_size
```

Read or change one value without editing TOML:

```bash
solidig config show
solidig config get estimation.daily_rate
solidig config set estimation.daily_rate 2200
solidig config set estimation.points_per_auditor_day 1500
solidig config set estimation.team_size 2
solidig config set defaults.source_dirs '["src", "contracts/core"]'
```

Use the profile explicitly:

```bash
solidig scan ./project --config ./solidig.toml
```

Every run stores the complete resolved profile beside the report. See the [full configuration reference](docs/CONFIGURATION.md), [calibration guide](docs/CALIBRATION.md), and [methodology](docs/METHODOLOGY.md).

## HTTP API

```bash
export SOLIDIG_ALLOWED_ROOTS="$HOME/Documents/coding"
solidig api --host 127.0.0.1 --port 8765
```

Analyze without writing artifacts:

```bash
curl -X POST http://127.0.0.1:8765/v1/analyze \
  -H 'content-type: application/json' \
  -d '{"target":"/home/user/Documents/coding/project","source_dirs":["src"]}'
```

Create a full report pack:

```bash
curl -X POST http://127.0.0.1:8765/v1/report \
  -H 'content-type: application/json' \
  -d '{"target":"/home/user/Documents/coding/project","output":"/home/user/solidig-runs"}'
```

See [API](docs/API.md) and the complete [CLI reference](docs/CLI.md).

## MCP

```bash
export SOLIDIG_ALLOWED_ROOTS="$HOME/Documents/coding"
solidig mcp
```

Tools:

- `analyze_solidity`
- `create_report_pack`
- `report_summary`
- `explain_file`

See [MCP](docs/MCP.md). The generated artifact format is documented in [Report format](docs/REPORT_FORMAT.md).

## What the score means

The score estimates **review work**, not security quality. A high score can be justified by the problem domain. A low score does not imply safety.

Subjective-looking labels such as “overengineering signal” are deterministic heuristics backed by visible evidence. They are deliberately called signals rather than verdicts.

## Current parser boundary

SoliDig masks comments and strings, matches balanced delimiters, locates declarations and callable bodies, and applies deterministic token patterns. The grammar coverage was reviewed against Solidity 0.8.36 features, including transient storage, custom errors, user-defined value types, explicit storage layouts, custom `using` directives, receive/fallback functions, and modern call forms.

It is not compiler-AST-backed. Parser confidence is therefore reported as medium, and uncertain metrics such as high-level external calls and likely storage writes are described as heuristics.

## Development

```bash
python -m pip install -e ".[dev,mcp]"
pytest
ruff check .
```

## Authorship

SoliDig is maintained and published by **mx-dec0de**. It rebuilds and formalizes the earlier Dissolvent complexity-scoring concept into a release-grade tool. See [AUTHORS.md](AUTHORS.md).

## License

MIT. See [LICENSE](LICENSE).
