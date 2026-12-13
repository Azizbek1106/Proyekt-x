# Deployment & operations

## Docker Compose (recommended)

```
web (nginx-unprivileged, :8080)  →  backend (uvicorn, 1 process)  →  postgres:16 + redis:7
```

```bash
cp .env.example .env
# edit .env yourself:
#   SECRET_KEY=<openssl rand -hex 32>
#   POSTGRES_PASSWORD=<openssl rand -hex 24>
#   ALLOW_REGISTRATION=true   (create your account, then set false and restart)
docker compose -f infra/docker-compose.yml --env-file .env up -d --build
docker compose -f infra/docker-compose.yml --env-file .env ps        # all "healthy"
curl -s localhost:8080/health
```

Hardening already in place: non-root users in both images, read-only root filesystems, all Linux
capabilities dropped, `no-new-privileges`, only the web port published, CSP and security headers,
nginx rate limits on `/api/v1/auth/*` (plus the backend's own limits).

### Things to keep in mind

- **One backend replica only.** Two engines would trade the same account twice.
- `APP_ENV=production` refuses to start with a weak `SECRET_KEY`.
- The `robotdata` volume holds the kill-switch latch and must persist.
- The schema is created on startup (`create_all`). Alembic migrations are on the roadmap; until then
  back up before upgrading.

## TLS

Put a TLS terminator in front of port 8080 — e.g. Caddy (`reverse_proxy localhost:8080` gives you
automatic Let's Encrypt), Traefik, or Cloudflare Tunnel. Then set
`CORS_ORIGINS=https://your.domain` in `.env`. WebSockets work through all of them.

## Emergency stop from the command line

```bash
docker compose -f infra/docker-compose.yml exec backend sh -c 'echo "{}" > /data/KILL_SWITCH'
```

The engine notices the file within a second, closes robot positions and latches. Re-arm from the UI
(Robot → Re-arm), which deletes the file.

Without Docker: create `apps/backend/data/KILL_SWITCH` (or your `DATA_DIR`).

## Backups

```bash
docker compose -f infra/docker-compose.yml exec -T postgres \
  pg_dump -U robot -d robot --format=custom > backup-$(date +%F).dump
# restore
docker compose -f infra/docker-compose.yml exec -T postgres \
  pg_restore -U robot -d robot --clean < backup-YYYY-MM-DD.dump
```

SQLite (no Docker): stop the app and copy `apps/backend/data/robot.db`.

## Updating

```bash
git pull
# back up first (above)
docker compose -f infra/docker-compose.yml --env-file .env up -d --build
```

Shutdown is graceful (30 s): the engine stops, state is persisted, the broker disconnects. Open
positions stay open at the broker with their stop-loss (MT5) — or **without** one for spot
exchanges, see [broker-setup.md](broker-setup.md).

## Monitoring

- `GET /live` — process alive. `GET /ready` — engine running. `GET /health` — broker connection,
  latency, DB, heartbeat age, error count. Point an uptime monitor at `/health` and alert on
  `"status": "degraded"`.
- Logs are JSON lines on stdout: `docker compose … logs -f backend`.
- Settings → Admin shows the audit log; `GET /api/v1/admin/errors` lists recent engine errors.

## Without Docker

See the README quick start. For a single process, build the frontend (`npm run build`) and the
backend serves it on :8000. Run it under systemd with `Restart=always`.
