# Configuration reference

SoliDig uses a versioned TOML profile. The resolved profile controls scope discovery, report generation, effort estimation, heuristic thresholds, and every score weight.

## Create and use a profile

```bash
solidig init
solidig scan ./project --config ./solidig.toml
```

Write elsewhere or replace an existing file deliberately:

```bash
solidig init ./profiles/defi.toml
solidig init ./solidig.toml --force
```

Inspect or change individual settings:

```bash
solidig config show --config ./solidig.toml
solidig config get estimation.points_per_auditor_day --config ./solidig.toml
solidig config set estimation.points_per_auditor_day 1500 --config ./solidig.toml
solidig config set defaults.source_dirs '["src", "contracts"]' --config ./solidig.toml
```

`config set` validates the value type and rewrites a complete resolved profile. Arrays must be valid JSON. Strings containing punctuation or spaces should be quoted as JSON strings.

## Resolution and reproducibility

The packaged profile is always loaded first. A file supplied through `--config` is then deep-merged over it and validated. A generated `solidig.toml` is not silently discovered; pass it explicitly so the active profile is unambiguous.

Every report pack includes `solidig.resolved.toml`, which is the exact configuration used for that run. Keep this file with commercial quotes and historical comparisons.

## Profile metadata

| Key | Meaning |
|---|---|
| `profile.name` | Human-readable profile name, such as `balanced` or `defi-strict`. |
| `profile.version` | Version of the scoring/calibration profile. Change it whenever weights, thresholds, or estimation policy changes. |
| `profile.description` | Plain-language purpose and limitations. |
| `profile.tested_solidity` | Latest Solidity grammar version against which parser coverage was reviewed. It is not a compiler compatibility claim. |

## Scope and artifact defaults

| Key | Meaning |
|---|---|
| `defaults.output_dir` | Run-pack destination used when `--output` is omitted. |
| `defaults.source_dirs` | Candidate source roots checked in order. When none exist, the project root is scanned and a warning is recorded. |
| `defaults.exclude_dirs` | Directory names omitted anywhere in the source tree. |
| `defaults.exclude_globs` | Path patterns omitted from the scope. |
| `defaults.include_tests` | Includes test/mock/script globs when `true`; CLI `--include-tests` can override it. |
| `defaults.generate_pdf` | Produces `report.pdf`. |
| `defaults.generate_markdown` | Produces `summary.md`. |
| `defaults.max_functions_per_file_in_pdf` | Maximum ranked functions printed for each file in the PDF. JSON remains complete. |

### Scope warnings

- Excluding `lib`, `vendor`, and `node_modules` avoids charging the project for vendored dependencies.
- Tests and mocks are excluded by default because the headline estimate targets production review scope.
- For a full repository review, enable tests explicitly and use a separately versioned profile.
- Source directories cannot escape the selected project root.

## Effort, duration, and price

| Key | Effect |
|---|---|
| `estimation.points_per_auditor_day` | Primary throughput calibration. Lower values increase auditor-days and price; higher values reduce them. |
| `estimation.minimum_days` | Minimum auditor-day estimate for small scopes. |
| `estimation.lower_multiplier` | Multiplier applied to the base effort for the lower bound. |
| `estimation.upper_multiplier` | Multiplier applied to the base effort for the upper bound. |
| `estimation.contingency_percent` | Additional uncertainty applied only to the upper bound. |
| `estimation.daily_rate` | Price per auditor-day. It does not change complexity or duration. |
| `estimation.currency` | Display currency label; no exchange-rate conversion is performed. |
| `estimation.team_size` | Divides auditor-days into approximate calendar days. It does not reduce total effort or price. |

Formulas:

```text
base_days = total_points / points_per_auditor_day
lower_days = max(minimum_days, base_days × lower_multiplier)
upper_days = max(lower_days, base_days × upper_multiplier × (1 + contingency_percent / 100))
price_lower = lower_days × daily_rate
price_upper = upper_days × daily_rate
calendar_lower = lower_days / team_size
calendar_upper = upper_days / team_size
```

Examples:

```bash
# Change price only.
solidig config set estimation.daily_rate 2200 --config ./solidig.toml
solidig config set estimation.currency '"USD"' --config ./solidig.toml

# Make estimates more conservative and longer.
solidig config set estimation.points_per_auditor_day 1500 --config ./solidig.toml
solidig config set estimation.upper_multiplier 1.50 --config ./solidig.toml
solidig config set estimation.contingency_percent 25 --config ./solidig.toml

# Show approximate delivery time for two auditors.
solidig config set estimation.team_size 2 --config ./solidig.toml
```

See [Calibration](CALIBRATION.md) before using the estimate for commercial quoting.

## Heuristic thresholds

Thresholds create reviewability penalties and evidence-backed project signals. They do not hide or alter raw metric counts.

| Key | Meaning |
|---|---|
| `thresholds.function_long_lines` | Function code-line threshold for `long_function`. |
| `thresholds.function_very_long_lines` | Function code-line threshold for `very_long_function`. |
| `thresholds.file_large_code_lines` | File code-line threshold for `large_file`. |
| `thresholds.file_very_large_code_lines` | File code-line threshold for `very_large_file`. |
| `thresholds.nesting_warn` | Nesting depth after which excess nesting starts contributing points. |
| `thresholds.nesting_high` | High-nesting signal threshold. |
| `thresholds.concentration_warn_percent` | Complexity share concentrated in top files that triggers a warning signal. |
| `thresholds.overengineering_warn` | Composite deterministic threshold for the overengineering signal. |

## Weight dimensions

Every metric belongs to exactly one dimension and all weights must be non-negative.

- `weights.volume`: amount of auditable surface.
- `weights.control_flow`: branches, loops, guards, recursion, and nesting.
- `weights.state_data`: persistent state, data shapes, arithmetic boundaries, and storage semantics.
- `weights.interaction`: external execution, deployment, ABI boundaries, assembly, and chain context.
- `weights.architecture`: inheritance, imports, visibility, extension points, and modifier application.
- `weights.reviewability`: documentation and size-related review friction.

The score contribution is always:

```text
metric count × configured weight = points
```

Set a weight to `0` to retain the raw metric while removing its score contribution. Do not delete known metrics: keeping the full map makes profiles comparable and reports explainable.

## Metric explanations

`metric_explanations` supplies the human-readable reason printed in JSON and reports for each metric. Keep every weighted metric documented. Changing the explanation does not change scoring.

## Complete shipped profile

This is the exact default profile included with SoliDig 0.2.0:

```toml
[profile]
name = "balanced"
version = "1.0"
description = "Transparent general-purpose Solidity audit-effort profile. Grammar coverage reviewed against Solidity 0.8.36; calibrate before commercial quoting."
tested_solidity = "0.8.36"

[defaults]
output_dir = "solidig-runs"
source_dirs = ["src", "contracts"]
exclude_dirs = [".git", ".github", "node_modules", "lib", "vendor", "out", "cache", "artifacts", "broadcast", "coverage", "docs"]
exclude_globs = ["**/*.t.sol", "**/*Test.sol", "**/*Mock.sol", "**/mocks/**", "**/test/**", "**/tests/**", "**/script/**", "**/scripts/**"]
include_tests = false
generate_pdf = true
generate_markdown = true
max_functions_per_file_in_pdf = 8

[estimation]
points_per_auditor_day = 1800.0
minimum_days = 1.0
lower_multiplier = 0.80
upper_multiplier = 1.35
contingency_percent = 20.0
daily_rate = 1500.0
currency = "USD"
team_size = 1

[thresholds]
function_long_lines = 80
function_very_long_lines = 160
file_large_code_lines = 500
file_very_large_code_lines = 1000
nesting_warn = 4
nesting_high = 6
concentration_warn_percent = 45.0
overengineering_warn = 55.0

[weights.volume]
file = 20
contract = 250
abstract_contract = 200
interface = 100
library = 150
function = 100
constructor = 200
modifier = 150
receive = 250
fallback = 100
state_variable = 50
argument = 5
return_value = 2
event = 10
error = 10
struct = 50
enum = 10
user_defined_value_type = 20

[weights.control_flow]
if = 10
ternary = 15
for = 25
while = 20
do_while = 25
try_catch = 50
recursion = 40
require = 25
assert = 30
revert = 20
max_nesting_excess = 25

[weights.state_data]
mapping = 15
array = 10
dynamic_type = 10
custom_type = 25
storage_write = 15
immutable = 10
constant = 2
unchecked = 50
transient = 25
custom_storage_layout = 100
delete = 10
bitwise = 10

[weights.interaction]
low_level_call = 50
staticcall = 25
delegatecall = 100
transfer_send = 35
external_call = 8
new_contract = 100
create2 = 150
selfdestruct = 150
assembly = 100
abi_encode = 10
abi_encode_packed = 15
abi_decode = 30
tx_origin = 30
block_context = 10
msg_value = 5
emit = 5

[weights.architecture]
import = 25
inheritance = 50
using_directive = 150
override = 15
virtual = 10
public_visibility = 20
external_visibility = 15
internal_visibility = 5
payable = 50
modifier_use = 10

[weights.reviewability]
missing_natspec = 10
long_function = 50
very_long_function = 150
large_file = 100
very_large_file = 300
comment_debt = 40

[metric_explanations]
file = "Source file entering the audit scope."
contract = "Concrete contract with deployable state and behavior."
abstract_contract = "Abstract contract contributing inherited behavior."
interface = "Interface that expands the externally visible surface."
library = "Library that introduces shared behavior and call indirection."
function = "Function requiring independent path and invariant review."
constructor = "Deployment-time logic with one-shot state effects."
modifier = "Reusable pre/post-condition logic applied across functions."
receive = "Native-currency receive path."
fallback = "Fallback dispatch path."
state_variable = "Persistent state item requiring invariant review."
argument = "Function or event parameter."
return_value = "Returned value requiring data-flow review."
event = "Event declaration and emitted-state observability surface."
error = "Custom error declaration."
struct = "Composite data structure."
enum = "Finite state/value set."
user_defined_value_type = "User-defined value type and its conversion boundary."
if = "Conditional branch."
ternary = "Inline conditional branch."
for = "Bounded or unbounded for-loop."
while = "Potentially unbounded while-loop."
do_while = "Potentially unbounded do/while-loop."
try_catch = "External-call error branch."
recursion = "Function calls itself directly."
require = "Runtime guard and revert branch."
assert = "Invariant assertion."
revert = "Explicit revert branch."
max_nesting_excess = "Control-flow nesting above the configured review threshold."
mapping = "Mapping-backed state or data type."
array = "Array-backed state or data type."
dynamic_type = "Dynamic bytes, string, or unsized array."
custom_type = "User-defined or non-primitive data type."
storage_write = "Likely persistent-state mutation."
immutable = "Immutable deployment-time state."
constant = "Compile-time constant."
unchecked = "Arithmetic block bypassing checked overflow semantics."
transient = "Transaction-scoped transient state."
custom_storage_layout = "Explicit storage-base layout requiring upgrade and slot review."
delete = "State or data reset operation."
bitwise = "Bitwise operation with representation and masking concerns."
low_level_call = "Low-level call with manual success and return-data handling."
staticcall = "Low-level read-only external call."
delegatecall = "Code execution in caller storage context."
transfer_send = "Member call named transfer or send; may represent token movement or native-currency transfer and requires value-flow review."
external_call = "Likely high-level call through another object or contract."
new_contract = "Runtime contract deployment."
create2 = "Deterministic low-level contract deployment."
selfdestruct = "Contract destruction or forced-value transfer semantics."
assembly = "Inline Yul/assembly requiring lower-level review."
abi_encode = "ABI encoding operation."
abi_encode_packed = "Packed ABI encoding with collision considerations."
abi_decode = "ABI decoding and type-boundary operation."
tx_origin = "Transaction-origin dependency."
block_context = "Block-dependent behavior."
msg_value = "Native value entering the call path."
emit = "Event emission."
import = "Imported source dependency."
inheritance = "Inheritance edge and inherited behavior."
using_directive = "Library extension or operator binding."
override = "Overridden inherited behavior."
virtual = "Extension point for derived contracts."
public_visibility = "Publicly callable or getter surface."
external_visibility = "Externally callable surface."
internal_visibility = "Internal cross-function surface."
payable = "Value-bearing function path."
modifier_use = "Modifier application on a callable path."
missing_natspec = "Public-facing declaration without adjacent NatSpec."
long_function = "Function exceeds the configured line threshold."
very_long_function = "Function greatly exceeds the configured line threshold."
large_file = "File exceeds the configured code-line threshold."
very_large_file = "File greatly exceeds the configured code-line threshold."
comment_debt = "Low comment coverage on a non-trivial file."
```

## Profile change policy

When changing any weight, threshold, or estimation control:

1. Change `profile.name` when the use case changes.
2. Increment `profile.version`.
3. Record the rationale and evidence.
4. Keep the resolved profile with every report and quote.
5. Do not compare scores from different profile versions as though they were identical.
