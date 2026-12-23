# Run Reachly with Docker

For a single computer, start with SQLite. The default install runs the web app and a separate background worker. It needs no provider key and publishes one port on this computer only. For a shared server, use the [HTTPS setup](#serve-a-private-team-over-https) before anyone enters credentials.

## Start on one computer

1. Install [Docker Desktop](https://docs.docker.com/desktop/) with Linux containers, or [Docker Engine](https://docs.docker.com/engine/install/) and the Compose plugin on Linux. Use Engine 28 or newer. [Older engines had a localhost publishing limitation](https://docs.docker.com/engine/network/port-publishing/).
2. Start Docker. Open a terminal in the Reachly checkout, in the directory containing `compose.yaml`.
3. Run the following commands. The first build downloads pinned base images, npm packages and Python wheels. The computer running Docker needs internet access for that build. Python and Node run in the build containers.

```sh
docker version
docker compose version
docker compose up --build --wait
```

Open [Reachly](http://127.0.0.1:7788/app/). Use the exact address. Select the demo to try sample companies, drafts and a simulated campaign, or create a private workspace. Save the workspace ID and passphrase in your password manager. Reachly has no hosted recovery service. The [landing page](http://127.0.0.1:7788/) and [documentation](http://127.0.0.1:7788/docs/) share the same origin.

Check [service health](http://127.0.0.1:7788/api/health). Look for `"status": "ok"` and `"worker": true`. The worker signal comes from its recent heartbeat in the database. It can take up to two minutes to expire if a worker stops. Finish any active send before stopping the services.

| What you want to do | Command |
| --- | --- |
| See service health and port mappings | `docker compose ps` |
| Read the latest logs | `docker compose logs --tail 60 api worker` |
| Stop both processes | `docker compose stop` |
| Start the same installation | `docker compose up --wait` |
| Remove the containers while keeping the data | `docker compose down` |

**Keep the named volumes.** Adding `--volumes` to `down` can delete every workspace and its vault key. Preserve the same Compose project name across restarts and upgrades. The default project name comes from the checkout directory. Renaming or moving it can select a different volume.

## Choose the deployment

The following options are for new installations. [Back up](#backup-and-recovery) before changing an existing installation. Switching the database configuration selects a different database. It does not copy records between SQLite and PostgreSQL.

| Choice | Files, in order | Data to preserve |
| --- | --- | --- |
| Local SQLite | `compose.yaml` | `reachly-data` contains the database and `vault.key`. |
| Local PostgreSQL | Add `compose.postgres.yaml` | `postgres-data` contains the database. Keep `reachly-data` for its vault key and preserve the database secrets. |
| HTTPS with either database | Append `docker/compose.https.yaml` | Keep the database volume and the external secrets directory, including the original `vault.key`. |

The volumes are prefixed with the Compose project name. Protect the Docker host, its administrative accounts, disks and backups. Provider credentials are encrypted with the vault key. Other records, including contacts, campaign text and replies, are readable by a database administrator. A copy of both the vault and the database exposes the stored credentials.

### Prepare secrets for PostgreSQL or HTTPS

The default local SQLite setup generates a key in its own volume. For the other modes, prepare independent credentials outside the checkout and any cloud-synced directory. The optional helper needs Python 3.13+ on Windows or Python 3.11+ on Linux and macOS. It creates a **new** private directory and refuses to overwrite one. Use an existing private parent folder.

```sh
export REACHLY_SECRETS_DIR="$HOME/.reachly-production"
python3 docker/init_secrets.py "$REACHLY_SECRETS_DIR"
```

PowerShell equivalent on Windows with Docker Desktop and Python 3.13 or newer

```powershell
$env:REACHLY_SECRETS_DIR = Join-Path $env:LOCALAPPDATA "ReachlyServerSecrets"
python docker/init_secrets.py $env:REACHLY_SECRETS_DIR
```

You can provision the same files with your secrets manager. Use UTF-8, one value per file, with no byte-order mark. Do not paste the contents into a Compose file, terminal history, screenshot or support ticket.

| File | Purpose |
| --- | --- |
| `vault.key` | URL-safe base64 encoding of 32 random bytes, including padding. The HTTPS overlay uses this key. **Every process and recovery needs the original key.** |
| `setup-code` | Registration code of at least 16 characters. Share privately with trusted workspace owners. This code works for additional registrations until rotated. |
| `db-admin-password` | Random bootstrap password of at least 24 characters, mounted into the PostgreSQL service only. |
| `db-password` | Different random password of at least 24 characters for the restricted `reachly` database user. |

[Compose mounts individual files](https://docs.docker.com/compose/how-tos/use-secrets/) into permitted services. On Unix the helper protects the containing directory with mode `0700` and sets each file to `0444` so separately mapped container users can read their file. Keep the directory private. Do not move those files loose into a shared location. On Windows the helper uses [Python's restricted directory permissions](https://docs.python.org/3.13/library/os.html#os.mkdir). Manage these files as secrets even though the container root filesystems are read-only.

### Use the bundled PostgreSQL service

Run this block in the shell where you set `REACHLY_SECRETS_DIR`. For a remote deployment, go directly to the HTTPS section.

```sh
export COMPOSE_PROJECT_NAME=reachly-pg
export COMPOSE_FILE=compose.yaml:compose.postgres.yaml
docker compose config --quiet
docker compose up --build --wait
```

On Windows PowerShell set `$env:COMPOSE_PROJECT_NAME = "reachly-pg"` and `$env:COMPOSE_FILE = "compose.yaml;compose.postgres.yaml"` before the same two Docker commands. Use the same settings for every subsequent command, including backups and updates. Set `REACHLY_PORT` to a free port such as `7789` when keeping another installation open.

The [initialization script](../../docker/init-db.sql) runs on an empty dedicated PostgreSQL volume. It gives the app role permission to connect and create its schema objects. It has no superuser, database-creation, role-management or replication privileges. Only the app and worker share the private database network. Port 5432 has no host mapping. To rotate database passwords on an existing volume, coordinate the database role changes and secret files during maintenance. Replacing a file alone leaves existing database roles unchanged.

A separate PostgreSQL service improves storage administration and recovery options. The engine serializes writes using a transaction-level advisory lock. Use workload-specific tests before adding workers or promising high availability.

## Serve a private team over HTTPS

Start on a host you administer with a domain you control, persistent local storage, a firewall and an HTTPS reverse proxy. Keep port 7788 on loopback. For public certificates, configure DNS and an appropriate challenge route according to [Caddy's automatic HTTPS guide](https://caddyserver.com/docs/automatic-https). Use a dedicated hostname at the root path.

Prepare the four secrets above. The following example uses PostgreSQL. For SQLite, remove `compose.postgres.yaml:` from `COMPOSE_FILE`. Replace the example hostname.

```sh
export COMPOSE_PROJECT_NAME=reachly-team
export COMPOSE_FILE=compose.yaml:compose.postgres.yaml:docker/compose.https.yaml
export REACHLY_SECRETS_DIR="$HOME/.reachly-production"
export REACHLY_ORIGIN=https://outreach.example.org
docker compose config --quiet
docker compose up --build --wait
```

Use the [example Caddyfile](../../docker/Caddyfile.example) and [shared proxy settings](../../docker/reachly.caddy) together in the same directory on the proxy host. Replace the hostname and adjust the loopback upstream if the port changed. Validate the configuration with `caddy validate --config /path/to/Caddyfile --adapter caddyfile` before loading it in your proxy. Follow the [Caddy reverse proxy reference](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) for equivalent settings on a larger installation.

- Terminate TLS at the host proxy. Preserve the exact public `Host`, including any non-default port, and the browser's `Origin`. The server ignores proxy-supplied forwarding headers. The example keeps trailing-slash redirects on HTTPS.
- Keep API responses out of shared caches. Restrict authentication attempts per client at the edge. Backend throttling sees the proxy address. Do not log credentials, cookies, query strings, OAuth codes or unsubscribe tokens.
- The HTTPS mode requires a setup code for new workspaces and uses a secure HTTP-only session cookie. The overlay disables the demo by default. Open the private hostname, verify HTTPS and health, then register using the value in `setup-code`. A workspace has one owner credential. Issue narrowly scoped API keys for integrations and keep separate client workspaces.
- If configuring mail OAuth, register `https://outreach.example.org/api/oauth/callback` with the provider using your actual origin. Keep `/unsubscribe/` reachable to recipients if live messages include those links. An additional VPN or login wall must allow those recipient actions.
- Restrict provider egress to what your installation uses. Enable only the integrations and sending identities you have authorized. Verify suppression handling and provider settings before any live launch.

Store the non-secret deployment settings in your service manager or a private operations file. Load them consistently for every future Compose command. Keep public DNS, certificate issuance and production credentials separate from the local integration test.

## Backup and recovery

The workspace JSON export is useful for inspecting or moving records. A recovery also needs the database, its matching vault key and the deployment settings. Use a dedicated encrypted backup location with restricted access. Keep the key separately, ideally on another protected device. Always use a fresh destination. Only restore trusted backups.

The optional [backup helper](../../docker/backup.py) runs on the host. It uses the current Compose files, project name and Docker context. It handles binary streams directly on both Windows and Unix. Use Python 3.13+ on Windows or 3.11+ elsewhere. The source API must be running. Allow room for one additional database copy on the SQLite volume during backup. For the most predictable recovery point, pause live campaigns and finish pending work before taking a snapshot.

For local SQLite or local PostgreSQL, choose two new directories under existing private parents. Keep these example names only for the first snapshot.

```sh
python3 docker/backup.py create "$HOME/reachly-backup-01" --vault "$HOME/reachly-vault-01"
```

On Windows use `python` in place of `python3`. PowerShell example

```powershell
python docker/backup.py create "$env:LOCALAPPDATA\ReachlyBackup01" --vault "$env:LOCALAPPDATA\ReachlyVault01"
```

When using the HTTPS overlay the key is already supplied externally. Omit `--vault` and back up the original secrets directory separately through your secrets manager.

```sh
python3 docker/backup.py create "$HOME/reachly-backup-01"
```

A complete backup contains `manifest.json` and either `reachly.sqlite3` or `reachly.dump`. The manifest checks the contents and the matching key by SHA-256. It detects accidental mismatches. It cannot prove who produced the backup. SQLite uses its [online backup API](https://www.sqlite.org/backup.html) and an integrity check. PostgreSQL uses the [custom pg_dump archive format](https://www.postgresql.org/docs/17/app-pgdump.html) and verifies that the table of contents can be read. Only a successful recovery test proves you have the required files.

### Prove a recovery without overwriting a running server

1. Keep your source installation intact. Work from the same software revision and use the same database mode, Compose files, secrets and external origin. Choose a new project name for each attempt. Use an unused local port if the source is running. Keep the recovered copy isolated from public traffic.
2. In a separate shell with those settings loaded, run the commands below. Remove `--vault` for the HTTPS overlay. The helper checks the hashes, refuses existing containers or data volumes, builds the application and restores to new storage. For PostgreSQL it starts only the database and uses [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html) in one transaction. It verifies the schema and vault on the recovered copy. Leave the source volumes in place.
3. Check the recovered data with the worker stopped. Reconcile past sends, pending replies, opt-outs, suppressions, scheduled automations and any credentials or sessions revoked after the backup. Restored jobs could otherwise send twice. Expire or revoke obsolete access before reconnecting the installation. A test recovery should remain offline.

```sh
export COMPOSE_PROJECT_NAME=reachly-recovery-01
export REACHLY_PORT=7791
python3 docker/backup.py restore "$HOME/reachly-backup-01" --vault "$HOME/reachly-vault-01"
docker compose up --no-deps --wait api
```

For the default local mode, open [the recovered workspace](http://127.0.0.1:7791/app/). For HTTPS, route a private maintenance proxy to the recovery port under the configured origin. Keep the old worker stopped before any actual cutover. Only when ready to resume approved work, start the recovered worker using `docker compose up --wait worker`. Restore your original shell settings before controlling the source again.

### Update or roll back

1. Record the current revision and configuration. Take and test a backup. If you plan to update the PostgreSQL major version, treat it as a separate database migration.
2. Build the reviewed revision with `docker compose build api`. The same application image serves the API and worker. Digest pins keep the base images fixed until deliberately updated.
3. During a maintenance window stop the worker and API. Keep PostgreSQL running when present. Migrations use a database transaction and fail on an unknown newer schema or mismatched vault.

```sh
docker compose stop worker api
docker compose run --rm --no-deps -T api python -m engine migrate
docker compose up --wait
docker compose ps
```

Verify health, sign-in and a private export after the update. If a deployment fails, keep the worker stopped. Preserve the failed state for diagnosis and recover the pre-upgrade snapshot under the original revision in a fresh project. Reconcile any actions after the backup before cutover. There is no automatic downgrade migration.

## Configuration reference

| Setting | Effect |
| --- | --- |
| `COMPOSE_PROJECT_NAME` | Chooses the project, image tag and volume prefix. Use a stable value. |
| `COMPOSE_FILE` | Ordered Compose files separated by a colon on Unix or a semicolon on Windows. |
| `REACHLY_PORT` | Loopback port on the host. Defaults to `7788`. |
| `REACHLY_ORIGIN` | Exact public scheme, hostname and optional port. Defaults to the matching loopback URL. Omit paths, query, fragment and trailing slash. |
| `REACHLY_DISABLE_DEMO` | Set to `1` to block new demos. Defaults to `0` locally and `1` with the HTTPS overlay. |
| `REACHLY_SECRETS_DIR` | Absolute path to the private directory on the Docker host for HTTPS or PostgreSQL. |
| `REACHLY_WORKER` | Set by Compose to `separate`. Keep one worker for the standard installation. |
| `REACHLY_DATA` | Container path `/var/lib/reachly`, writable only by UID 10001. Back it with a durable local volume. |
| `REACHLY_KEY`, `REACHLY_SETUP_CODE` | Runtime values loaded from mounted files by the HTTPS entry point. A regular local deployment instead creates the vault key on disk. |
| `REACHLY_POSTGRES` | Runtime PostgreSQL connection string derived from a mounted application password. The default SQLite build omits the PostgreSQL driver. |

The [entry point](../../docker/entry.py) resolves file-based secrets before starting either process. When running maintenance in a new one-off container, use `docker compose run --rm --no-deps -T api python -m engine migrate` with any required database already running. A raw `docker compose exec` process skips that initialization. If using `exec`, invoke `python docker/entry.py` before the maintenance command. Never print the environment.

For a separately operated PostgreSQL service, build with `DATABASE=postgres`, provide a dedicated least-privilege database and mount its connection string through `REACHLY_POSTGRES_FILE` for both processes in place of the bundled database password. Use a trusted CA and [full server verification](https://www.postgresql.org/docs/17/libpq-ssl.html). Preserve the same vault key for all processes. The included backup helper targets SQLite and the bundled PostgreSQL topology. Use your database administrator's restore procedure for an external service.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Docker cannot connect | Start the Linux engine, check `docker context show` and retry `docker version`. |
| The port is already allocated | Set `REACHLY_PORT` to an unused local port and run `docker compose up --wait` again. Change the proxy upstream if needed. |
| HTTP 421 or a login loop | Open the configured address exactly. `localhost` and `127.0.0.1` are different cookie hosts. Check that the proxy preserves `Host` and serves HTTPS. |
| HTTP 403 or 413 | Check the origin and registration code. The API uses the `X-Reachly: 1` header for JSON writes and requires a known request length of at most 3 MiB. Split large imports. |
| Jobs stay queued | Check `docker compose ps` and `docker compose logs --tail 60 worker`. Verify that both processes use the same database and vault. Investigate uncertain deliveries in sent mail before retrying anything. |
| Workspaces seem empty | Check the project name, Compose file order and volume prefix. Stop before writing to a newly initialized database if you expected existing records. |
| Vault or permission error | Restore the exact original key. Check directory ownership and access to the individual secret files. Avoid changing the service to root. |
| Database initialization failed | Inspect `docker compose logs --tail 80 postgres`. Confirm two different passwords and the original volume. Initialization runs once. For a failed first boot use a fresh project after fixing configuration. |
| Ollama is unreachable | The provider uses worker loopback. Host Ollama is separate from the worker container. Use the desktop or native worker on the machine running Ollama, or choose templates or a configured hosted model. Avoid exposing an unauthenticated inference server. |

## Verify the packaging

The [integration test](../../tests/docker_smoke.py) needs local Docker and Python 3.13. Run from the checkout. It uses unique temporary projects, random loopback ports, synthetic data and a simulated campaign. It never uses a real mailbox. The HTTPS variant starts a pinned Caddy image with a temporary internal CA trusted only by the test client. It changes no host certificate settings.

```sh
python3 tests/docker_smoke.py
python3 tests/docker_smoke.py --postgres --https
```

Add `--api-only` to skip Next compilation when testing backend changes. Each run checks access control, non-root service settings, a stopped worker and queued job, container replacement, discovery, research, verification, draft approval, simulated delivery and reply recording. It creates a backup and restores it in an independent project. It checks the recovered provider credential using a synthetic value, rejects a mismatched vault and protects existing volumes. It removes only its own disposable projects. Docker build caches and base images may remain.
