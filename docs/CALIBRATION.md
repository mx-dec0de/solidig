# Price and duration calibration

SoliDig separates four different concepts:

1. **Complexity points** — produced from measured source features and metric weights.
2. **Auditor-days** — total human review effort, independent of team size.
3. **Calendar days** — auditor-days divided by the configured team size.
4. **Price** — auditor-days multiplied by the configured daily rate.

Changing price must not silently change complexity. Changing team size must not silently reduce total human effort.

## Formula

```text
base auditor-days = total points / points_per_auditor_day
lower auditor-days = max(minimum_days, base × lower_multiplier)
upper auditor-days = max(lower, base × upper_multiplier × (1 + contingency_percent / 100))
calendar days = auditor-days / team_size
price = auditor-days × daily_rate
```

The bundled defaults are:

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
```

## What each setting changes

### `points_per_auditor_day`

The main duration calibration.

- Higher value: more points assumed reviewable per day; estimated duration and price decrease.
- Lower value: stricter/slower review assumption; estimated duration and price increase.
- Complexity points do not change.

```bash
solidig config set estimation.points_per_auditor_day 1500
```

Use this before changing individual metric weights. It adjusts the conversion globally without rewriting what the score means.

### `daily_rate`

Changes price only.

```bash
solidig config set estimation.daily_rate 2200
solidig config set estimation.currency '"USD"'
```

It does not change points, auditor-days, or calendar days.

### `team_size`

Changes displayed calendar duration only.

```bash
solidig config set estimation.team_size 2
```

Two auditors do not make the audit half as expensive. The model retains the same auditor-day range and price, then shows the simplified calendar range at the selected team size. Real scheduling may be less parallel because some review paths depend on others.

### `minimum_days`

Applies a floor to very small scopes.

```bash
solidig config set estimation.minimum_days 2
```

This is useful when setup, specification review, reporting, and debriefing create unavoidable overhead.

### Range controls

```bash
solidig config set estimation.lower_multiplier 0.85
solidig config set estimation.upper_multiplier 1.50
solidig config set estimation.contingency_percent 25
```

- `lower_multiplier` controls the optimistic bound.
- `upper_multiplier` controls the conservative bound before contingency.
- `contingency_percent` adds uncertainty to the upper bound.

These controls should express estimation uncertainty, not marketing preference.

## Worked example

For a project scoring **18,000 points** under the bundled defaults:

```text
base = 18,000 / 1,800 = 10.0 auditor-days
lower = 10.0 × 0.80 = 8.0 auditor-days
upper = 10.0 × 1.35 × 1.20 = 16.2 auditor-days
price = 8.0–16.2 × USD 1,500 = USD 12,000–24,300
```

With `team_size = 2`, the display becomes approximately **4.0–8.1 calendar days**, while effort and price remain **8.0–16.2 auditor-days** and **USD 12,000–24,300**.

With `daily_rate = 2,200`, the price becomes **USD 17,600–35,640** while duration remains unchanged.

With `points_per_auditor_day = 1,500`, the project becomes **9.6–19.4 auditor-days** under the same range controls. This is a stricter review-speed assumption, not a change to source complexity.

## When to change metric weights

Metric weights define what the score means. Change them only when repeated completed-audit evidence shows a specific systematic bias.

Examples:

```bash
solidig config set weights.interaction.delegatecall 140
solidig config set weights.control_flow.for 30
solidig config set weights.reviewability.missing_natspec 5
```

A weight change affects complexity points and therefore duration and price. Version the profile after any weight change:

```bash
solidig config set profile.name '"defi-strict"'
solidig config set profile.version '"1.1"'
```

## Recommended commercial workflow

1. Keep the bundled profile unchanged for public comparisons.
2. Create a separate internal profile for quotations.
3. Run at least 10 completed audits through the same scope rules.
4. Record actual auditor-days, not elapsed calendar days.
5. Fit `points_per_auditor_day` to the median result.
6. Set range controls from observed estimation error.
7. Set `daily_rate` from your commercial rate card.
8. Change individual weights only after a repeated metric-specific bias appears.
9. Store the resolved TOML with every quotation.
10. Present the estimate as a range, never as guaranteed effort or price.

## Suggested starting profiles

These are operational starting points, not market claims:

```toml
# Fast preliminary review
points_per_auditor_day = 2200.0
lower_multiplier = 0.75
upper_multiplier = 1.20
contingency_percent = 15.0

# Balanced manual audit planning
points_per_auditor_day = 1800.0
lower_multiplier = 0.80
upper_multiplier = 1.35
contingency_percent = 20.0

# Strict DeFi / accounting-heavy planning
points_per_auditor_day = 1400.0
lower_multiplier = 0.85
upper_multiplier = 1.50
contingency_percent = 25.0
```

Do not call a profile calibrated until it has been checked against your own completed work.
