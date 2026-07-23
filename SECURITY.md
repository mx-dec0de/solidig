# Security policy

SoliDig reads source code and writes reports. It does not execute Solidity project build scripts, package managers, compiler hooks, or repository code.

Remote Git scans use argument-array subprocesses, reject credential-bearing URLs, clone into a temporary directory, initialize submodules, and remove the temporary copy after analysis.

The API and MCP server restrict local targets through `SOLIDIG_ALLOWED_ROOTS`. Remote cloning is disabled for services unless `SOLIDIG_ALLOW_REMOTE=1` is explicitly set.

Report findings are heuristic measurements, not security findings. Do not use SoliDig output as evidence that a contract is safe.
