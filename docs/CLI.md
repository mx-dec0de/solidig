# CLI reference

## Global

```bash
solidig --version
solidig --help
```

## `doctor`

Check Python, Git, required runtime packages, and optional MCP support.

```bash
solidig doctor
```

## `init`

Write a complete editable configuration.

```bash
solidig init
solidig init ./profiles/defi.toml
solidig init --force
```

The command refuses to overwrite an existing file unless `--force` is supplied.

## `config`

Show the resolved configuration:

```bash
solidig config show
solidig config show --config ./profiles/defi.toml
```

Read one value:

```bash
solidig config get estimation.daily_rate
solidig config get estimation.points_per_auditor_day --config ./profiles/defi.toml
```

Set one value:

```bash
solidig config set estimation.daily_rate 2200
solidig config set estimation.currency '"EUR"'
solidig config set estimation.team_size 2
solidig config set defaults.source_dirs '["src", "contracts"]'
```

Values are parsed as JSON when possible. Strings that could be confused with numbers, booleans, arrays, or objects should be quoted as JSON strings.

## `scan`

Analyze a local directory:

```bash
solidig scan /path/to/project --output ./solidig-runs
```

Select one or more source roots:

```bash
solidig scan /path/to/project \
  --source-dir src \
  --source-dir contracts/core \
  --output ./solidig-runs
```

Include tests and mocks:

```bash
solidig scan /path/to/project --include-tests
```

Use a named profile:

```bash
solidig scan /path/to/project --config ./profiles/defi.toml
```

Analyze a Git repository and optional ref:

```bash
solidig scan https://github.com/Uniswap/v4-core.git \
  --ref main \
  --source-dir src \
  --output ./solidig-runs
```

Remote repositories are cloned into a temporary directory with submodules and removed after analysis. SoliDig does not execute the target project.

## `inspect`

Print the compact project result from a run directory or `report.json`.

```bash
solidig inspect ./solidig-runs/<run-id>
solidig inspect ./solidig-runs/<run-id>/report.json
```

## `explain`

Print the complete record for one scoped file, including metrics, weighted contributions, functions, and explanations.

```bash
solidig explain ./solidig-runs/<run-id> src/PoolManager.sol
```

The file path must match the path stored in `report.json`.

## `api`

Run the local FastAPI service:

```bash
export SOLIDIG_ALLOWED_ROOTS="$HOME/Documents/coding"
solidig api --host 127.0.0.1 --port 8765
```

Do not expose the bundled service publicly without an authenticated reverse proxy.

## `mcp`

Run the optional stdio MCP server:

```bash
python -m pip install -e '.[mcp]'
export SOLIDIG_ALLOWED_ROOTS="$HOME/Documents/coding"
solidig mcp
```

See [API](API.md), [MCP](MCP.md), and [Security](../SECURITY.md).
