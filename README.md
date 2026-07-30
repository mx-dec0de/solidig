# SoliDig

<p align="center">
  <img
    src="docs/assets/readme/index.png"
    alt="SoliDig — explainable Solidity audit-effort estimation"
    width="760"
  >
</p>

**SoliDig estimates Solidity review complexity, auditor time, price range, and structural hotspots before the formal audit-scoping process begins.**

It scans local projects or public Git repositories, applies a transparent scoring profile, and produces PDF, JSON, Markdown, and provenance artifacts.

SoliDig does not find vulnerabilities and does not replace a security audit.

## Quick start

```bash
git clone https://github.com/mx-dec0de/solidig.git
cd solidig

python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Scan a local project:

```bash
solidig scan ./my-solidity-project
```

Scan a public repository:

```bash
solidig scan https://github.com/Uniswap/v4-core.git
```

The built-in balanced profile already uses common Solidity source directories such as `src` and `contracts`, excludes tests and generated files, and writes results to `solidig-runs`.

<p align="center">
  <img
    src="docs/assets/readme/terminal.png"
    alt="Running a SoliDig scan from the terminal"
    width="760"
  >
</p>

## What you receive

Every scan creates a new immutable run directory:

```text
solidig-runs/<timestamp>-<source-hash>/
├── report.pdf
├── report.json
├── summary.md
├── solidig.resolved.toml
└── manifest.json
```

The report includes:

- total complexity points;
- estimated auditor-days;
- configurable price range;
- dimension breakdown;
- file and function hotspots;
- reviewability and architecture signals;
- exact source hash and scoring profile.

<p align="center">
  <img
    src="docs/assets/readme/report.png"
    alt="Example SoliDig PDF report"
    width="760"
  >
</p>

Inspect an existing run:

```bash
solidig inspect ./solidig-runs/<run-id>
```

Explain one file:

```bash
solidig explain ./solidig-runs/<run-id> src/PoolManager.sol
```

## How it works

<p align="center">
  <img
    src="docs/assets/readme/flow.png"
    alt="SoliDig analysis flow from Solidity source to report"
    width="760"
  >
</p>

SoliDig follows a visible process:

```text
Solidity source
→ detected code features
→ configured weights
→ function and file scores
→ project complexity
→ time and price estimates
```

The basic scoring rule is:

```text
metric count × configured weight = contribution
```

Contributions are grouped into six dimensions:

- volume;
- control flow;
- state and data;
- interaction;
- architecture;
- reviewability.

The resulting complexity score is separate from the assumptions used to calculate time and price.

```text
complexity points ÷ points per auditor-day = base effort

effort range × daily rate = price range

auditor-days ÷ team size = approximate calendar duration
```

Changing the commercial rate does not change the complexity score. Changing team size affects estimated calendar duration, not the amount of review work.

## Transparent and adjustable scoring

<p align="center">
  <img
    src="docs/assets/readme/score.png"
    alt="Configurable SoliDig scoring categories and weights"
    width="760"
  >
</p>

The built-in balanced profile is a general starting point. Every detected feature and weight is stored in the resolved TOML profile beside the report.

Create your own profile:

```bash
solidig init ./my-profile.toml
```

Run a scan with it:

```bash
solidig scan ./my-solidity-project \
  --config ./my-profile.toml
```

You can adjust:

- individual Solidity feature weights;
- points processed per auditor-day;
- lower and upper estimate multipliers;
- contingency;
- daily rate and currency;
- team size;
- included source directories;
- excluded folders and file patterns;
- size and nesting thresholds.

Example:

```toml
[estimation]
points_per_auditor_day = 1800.0
minimum_days = 1.0
lower_multiplier = 0.80
upper_multiplier = 1.35
contingency_percent = 20.0
daily_rate = 1500.0
currency = "USD"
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

See:

- [Configuration reference](docs/CONFIGURATION.md)
- [Calibration guide](docs/CALIBRATION.md)
- [Methodology](docs/METHODOLOGY.md)

## Public example: Uniswap v4-core

Uniswap v4-core was used as one public and reproducible test case.

Using the balanced profile, SoliDig reported:

```text
46 Solidity files
2,661 code lines
74,992 complexity points
33.3–67.5 estimated auditor-days
USD 49,995–101,239 at USD 1,500 per auditor-day
```

These figures are not an official Uniswap audit quote. They show what the current public profile produces and which code features contributed to the result.

Read the full case study:

**[I Built SoliDig to Make Solidity Audit Estimates Explainable](https://medium.com/@dec0de/i-built-solidig-to-make-solidity-audit-estimates-explainable-c5e4abe2a5d3)**

## Interfaces

SoliDig can be used through:

- CLI;
- HTTP API;
- MCP;
- Python package;
- JSON, Markdown, and PDF artifacts.

Documentation:

- [CLI reference](docs/CLI.md)
- [HTTP API](docs/API.md)
- [MCP](docs/MCP.md)
- [Report format](docs/REPORT_FORMAT.md)

### HTTP API

```bash
export SOLIDIG_ALLOWED_ROOTS="$HOME/Documents/coding"
solidig api --host 127.0.0.1 --port 8765
```

### MCP

Install optional MCP support:

```bash
python -m pip install -e ".[mcp]"
```

Start the MCP server:

```bash
export SOLIDIG_ALLOWED_ROOTS="$HOME/Documents/coding"
solidig mcp
```

Available tools:

- `analyze_solidity`
- `create_report_pack`
- `report_summary`
- `explain_file`

## Current parser boundary

SoliDig masks comments and strings, matches balanced delimiters, locates declarations and callable bodies, and applies deterministic token patterns.

Its grammar coverage includes modern Solidity features such as:

- transient storage;
- custom errors;
- user-defined value types;
- explicit storage layouts;
- custom `using` directives;
- receive and fallback functions;
- modern call forms.

The analyzer is token- and brace-aware rather than compiler-AST-backed. Parser confidence is therefore reported as medium, and uncertain metrics are labeled as heuristics.

A high score does not mean bad code. A low score does not mean safe code.

## Development

```bash
python -m pip install -e ".[dev,mcp]"
python -m pytest
python -m ruff check .
```

## Feedback

Useful feedback includes:

- incorrect feature detection;
- missing sources of audit effort;
- unreasonable default weights;
- comparisons with completed audits;
- repositories where the ranking does not match expert judgment.

Open an issue with the repository, profile, and relevant report output.

## Authorship

SoliDig is maintained and published by **mx-dec0de**.

It rebuilds and formalizes the earlier Dissolvent complexity-scoring concept into a release-grade open-source tool.

See [AUTHORS.md](AUTHORS.md).

## License

MIT. See [LICENSE](LICENSE).