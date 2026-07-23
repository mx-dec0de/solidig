# MCP server

Install the optional official Python SDK integration:

```bash
python -m pip install -e ".[mcp]"
```

Run over stdio:

```bash
export SOLIDIG_ALLOWED_ROOTS="$HOME/Documents/coding"
solidig mcp
```

Available tools:

- `analyze_solidity`: complete in-memory analysis.
- `create_report_pack`: JSON, PDF, Markdown, resolved config, and manifest.
- `report_summary`: compact result from an existing run.
- `explain_file`: full metric and contribution record for one file.

The MCP server uses the same analyzer, configuration loader, and report writer as the CLI and HTTP API. There is no second scoring implementation.

For desktop clients, configure the command as the absolute path to the `solidig` executable inside the virtual environment and pass `mcp` as its argument.
