# Running Cited on a server

The public demo runs on one small virtual machine with Docker Compose. These steps
work on any Ubuntu 24.04 server with 2 cores and 4 GB of RAM or more.

```mermaid
flowchart LR
    browser([Browser]) -- HTTPS --> caddy[Caddy :443]
    subgraph server [One server, Docker Compose]
        caddy -- "/api/*" --> backend[FastAPI backend]
        caddy -- everything else --> frontend[Next.js]
        backend --> db[(Postgres + pgvector)]
    end
    backend -- passages and question --> models[Groq, then Gemini]
```

Only Caddy publishes ports. The app and the API share one address, so no
cross-origin requests are involved, and Caddy gets and renews the certificate.

## Before you start

- A server with a public host name that points to it.
- Ports 22, 80 and 443 open in the provider's firewall, and nothing else.
- A login with your SSH key and `sudo`.
- API keys for Groq and Gemini made for this server only.

The commands below use these two names:

```bash
SITE=cited.austriaeast.cloudapp.azure.com
KEY=~/.ssh/cited_azure
```

## First time

1. **Prepare the server.** Installs Docker, adds swap, turns off password logins,
   turns on automatic security updates, clones the repository into `/srv/cited/app`
   and schedules the nightly backup.

   ```bash
   ssh -i $KEY deploy@$SITE 'sudo bash -s' < deploy/server-setup.sh
   ```

2. **Enter the host name and keys**, on the server. They are written to
   `/srv/cited/.env`, readable only by you, and are never part of the repository.
   Run it again later to change a value; pressing Enter keeps the saved one.

   ```bash
   ssh -t -i $KEY deploy@$SITE /srv/cited/app/deploy/set-keys.sh
   ```

3. **Deploy.** From your clone:

   ```bash
   ./deploy.sh
   ```

   The first build downloads the retrieval models and takes several minutes.

## Every time after

```bash
./deploy.sh            # the commit you are on
./deploy.sh 1a2b3c4    # a particular one
```

It refuses a commit that is not on `main` or has not passed CI. It builds on the
server, waits for every service to be healthy, loads the demo library if needed and
checks `/api/health` from outside.

To use another server, set `CITED_SITE`, and `CITED_HOST` or `CITED_SSH_KEY` if the
login differs.

## Looking after it

All of these run on the server, from `/srv/cited/app`:

| Task | Command |
|---|---|
| State of the services | `deploy/compose.sh ps` |
| Backend log | `deploy/compose.sh logs --tail 100 backend` |
| Restart | `deploy/compose.sh restart` |
| Change a key or the daily cap | `deploy/set-keys.sh`, then `deploy/compose.sh up -d` |
| Back up now | `deploy/backup.sh` (dumps are kept in `/srv/cited/backups`) |
| Restore a dump | `deploy/compose.sh exec -T db pg_restore -U cited -d cited --clean --if-exists < FILE` |

**Rolling back** is deploying an older commit. If a newer one had changed the database
schema, first run `deploy/compose.sh exec backend alembic downgrade <revision>` while
the newer version is still running.

Point an uptime monitor at `https://$SITE/api/health`, so you hear about an outage
before a visitor does.

## Rehearsing locally

The production stack runs on a laptop without a certificate. Put the settings from
`backend/.env` in a file, add the lines below, and start it with that file:

```bash
SITE_ADDRESS=http://localhost
POSTGRES_PASSWORD=anything
HTTP_PORT=8088
HTTPS_PORT=8443
```

```bash
ENV_FILE=/path/to/that/file deploy/compose.sh up -d --build --wait
```

Then open http://localhost:8088. It is a separate Compose project, so the development
database is not touched.
