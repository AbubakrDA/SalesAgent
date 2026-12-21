"""Update README.md with deployment mode documentation."""

with open(r"D:\SalesAgent\README.md") as f:
    content = f.read()

new_section = """## Deployment Modes

The application supports three deployment modes, configured via `DEPLOY_MODE` environment variable
(default: `local`).

### `local`
- Uses SQLite (via `aiosqlite`) as the database
- In-process cache and queue
- SQLite FTS5 for vector search with app-layer tenant filter
- Run: `powershell -c "uv run uvicorn salesagent.main:app --host 0.0.0.0 --port 8000"`

### `docker`
- Uses PostgreSQL + Redis from `infra/docker-compose.yml`
- `pgvector` extension for vector search
- Postgres row-level security via `SET app.tenant_id`
- Run: `docker compose up -d`
- Requires: `uv run pytest -q -m requires_postgres` to run postgres-dependent tests

### `cloud`
- Uses managed Postgres/Redis via environment variables
- Secrets only from environment or secret manager
- Production-grade logging enabled
- `DEPLOY_MODE=cloud` refuses to start if required secrets are missing
- Run: `uv run salesagent-start` (production entrypoint)

Set `DEPLOY_MODE` in `.env`:
```powershell
$env:DEPLOY_MODE = "docker"
# or
$env:DEPLOY_MODE = "cloud"
```

"""

content = content.replace("## Getting Started", new_section + "## Getting Started")

with open(r"D:\SalesAgent\README.md", "w") as f:
    f.write(content)

print("README updated successfully")