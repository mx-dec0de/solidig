# HTTP API

Start the service:

```bash
export SOLIDIG_ALLOWED_ROOTS="/srv/contracts:/home/auditor/projects"
solidig api --host 127.0.0.1 --port 8765
```

The service denies local targets outside `SOLIDIG_ALLOWED_ROOTS`. Git URLs are disabled by default; set `SOLIDIG_ALLOW_REMOTE=1` only in an environment where outbound cloning is intended.

The bundled service has no authentication layer. Keep it bound to `127.0.0.1`, or place it behind your own authenticated reverse proxy.

## `GET /health`

Returns service status and version.

## `POST /v1/analyze`

Returns the complete report JSON without writing a run directory.

```json
{
  "target": "/srv/contracts/project",
  "config": "/srv/config/defi.toml",
  "source_dirs": ["src"],
  "include_tests": false
}
```

## `POST /v1/report`

Runs the same analyzer and writes the complete artifact pack.

```json
{
  "target": "/srv/contracts/project",
  "output": "/srv/reports",
  "source_dirs": ["src"]
}
```

FastAPI exposes interactive OpenAPI documentation at `/docs` while the service is running.
