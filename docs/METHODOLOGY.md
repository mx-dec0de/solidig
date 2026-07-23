# Methodology

## Purpose

SoliDig estimates the amount and shape of human review work in a Solidity codebase. It does not discover vulnerabilities, certify code, or predict the number of findings.

## Measurement pipeline

1. Resolve local or Git source and record provenance.
2. Select scoped `.sol` files from configured source roots and exclusions.
3. Mask comments and strings while preserving offsets and line numbers.
4. Locate contracts, interfaces, libraries, callable declarations, and balanced bodies.
5. Count explicit source features.
6. Multiply each count by its profile weight.
7. Aggregate contributions by function, file, folder, dimension, and project.
8. Convert total points to a configurable effort and price range.

Folder totals are cumulative by hierarchy: a parent includes all scoped descendants. Folder share rows therefore describe each subtree and are not intended to be added together.

## Dimensions

### Volume

The amount of independently reviewable surface: contracts, functions, constructors, variables, arguments, returns, structs, events, and related declarations.

### Control flow

Branches, loops, guards, reverts, recursion, try/catch paths, and nesting. These features increase path combinations and invariant work.

### State and data

Persistent state, mappings, arrays, dynamic types, custom types, storage writes, transient storage, unchecked arithmetic, and explicit storage layouts.

### Interaction

Low-level calls, delegate calls, value transfer, likely high-level calls, deployment, ABI operations, block context, assembly, and destruction semantics.

### Architecture

Imports, inheritance, library extensions, override/virtual surfaces, visibility, modifiers, and payable entry points.

### Reviewability

Missing NatSpec on public surfaces, long functions, large files, and low comment coverage. Reviewability adds effort but never subtracts from execution complexity.

## Original weights and corrections

The default profile keeps the recognizable Dissolvent values where they remain useful, including:

| Metric | Points |
|---|---:|
| `if` | 10 |
| ternary | 15 |
| `while` | 20 |
| `for` | 25 |
| try/catch | 50 |
| recursion | 40 |
| low-level call | 50 |
| staticcall | 25 |
| delegatecall | 100 |
| `new` | 100 |
| CREATE2 | 150 |
| assembly | 100 |
| unchecked | 50 |

The old model allowed negative documentation and trust bonuses to cancel logic complexity. SoliDig removes negative weights. Documentation quality is reported in a separate reviewability dimension.

## Effort calculation

```text
base auditor-days = total points / points_per_auditor_day
lower bound = max(minimum_days, base × lower_multiplier)
upper bound = max(lower bound, base × upper_multiplier × contingency)
price = auditor-days × configured daily_rate
```

The bundled conversion is a starting profile, not empirical proof. Commercial use requires calibration against completed audits.

## Heuristic signals

### Overengineering

Combines architecture share, files per 1,000 code lines, abstraction units per contract, and tiny-file ratio. It indicates review indirection, not whether abstractions are justified.

### Logic concentration

Measures the share of total effort in the top decile of files. It is not considered meaningful for projects with fewer than five files.

### Coupling

Uses import density, inheritance density, and abstraction density.

### Reviewability

Uses missing public NatSpec, long functions, file size, and reviewability points.

### Change risk

Combines coupling and logic concentration to estimate whether changes are likely to remain local or require broad review.

## Limitations

- The analyzer is not a Solidity compiler or type checker.
- It does not resolve dynamic dispatch or prove which calls are external.
- Likely storage writes are name-based and conservative.
- It does not account for tests, specifications, deployment state, prior audits, economic design, formal verification, or off-chain components unless separately included in commercial scope.
- A low score does not imply safety, and a high score does not imply poor engineering.
