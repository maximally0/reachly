# Run, build and verify Reachly 0.2.0

For a first look, use the **START-HERE.html** file in the release directory. It opens offline and links to the packages, video, source and checksums. The interactive web links use a local server on port 7788. The desktop programs include their own server and open their own window.

## Choose where to keep your workspace

| Path | First action | Where records stay |
| --- | --- | --- |
| Windows x64 | Open the portable EXE, or extract the ZIP and open `Reachly.exe` | `%LOCALAPPDATA%\Reachly\Data` |
| Debian 13 x86-64 | Install the DEB or extract the archive on a desktop with GTK and WebKitGTK | `$XDG_DATA_HOME/reachly` or `~/.local/share/reachly` |
| Docker preview below | Start Docker, then start both services | `reachly-preview_reachly-data` named volume |
| Source below | Install uv and Node 22, then run the single command | `~/.reachly` unless you choose another data directory |

Each row is a separate installation. Save your workspace ID and passphrase, back up the records and protect the matching vault key. Desktop stops processing jobs when its window closes. The Docker and source servers keep working while their processes are running.

### Start a local Docker preview

With Docker Desktop running Linux containers, or a supported Linux engine with Compose, open a terminal in the extracted source folder. Run this once to build a local preview with automatic restart disabled.

```sh
docker compose -p reachly-preview -f compose.yaml -f compose.preview.yaml up --build --wait
```

[Open the workspace](http://127.0.0.1:7788/app/) · [Website](http://127.0.0.1:7788/) · [Docs](http://127.0.0.1:7788/docs/) · [Templates](http://127.0.0.1:7788/gallery/) · [Health](http://127.0.0.1:7788/api/health) · [API schema](http://127.0.0.1:7788/api/openapi.json)

| Operation | Run in the same source directory |
| --- | --- |
| Inspect | `docker compose -p reachly-preview ps` |
| Stop with the data preserved | `docker compose -p reachly-preview stop` |
| Start again | `docker compose -p reachly-preview start` |
| Inspect recent errors | `docker compose -p reachly-preview logs --tail 50 api worker` |

Allow both processes to start. Health should show `"worker": true`. Keep the named volume. Take a backup before upgrading. The [deployment guide](deploy.md) covers the normal self-hosted command `docker compose up --build --wait`, custom ports, worker configuration, PostgreSQL, TLS and restore. Keep the same project name and configuration when operating on an existing installation. A different Compose project uses a different volume.

### Run from a source ZIP or checkout

Use Node 22 with npm and [uv](https://docs.astral.sh/uv/). The project selects Python 3.13. Run from the folder containing `pyproject.toml`. The initial build can download dependencies and requires internet access.

```sh
uv run --locked python scripts/start.py
```

On a fresh installation the launcher announces the package download, then the build. npm can report that three Next lint plugins list ESLint 9 as the latest supported peer. Reachly retains [the supported ESLint release line](https://eslint.org/version-support/). When these are the only warnings and installation succeeds, read the full output in `.cache/npm-peer-warnings.log`. Other warnings and failures remain in the terminal.

To run alongside the Docker preview, append `--port 7790` and open [the separate source instance](http://127.0.0.1:7790/app/). To reuse an unchanged local export, append `--reuse-build`. Stop with Ctrl+C. Rebuild and restart the engine after changing the website. The server derives the inline script policy from the files in `out/` at startup.

## Check a change

Use the [contributor guide](../../CONTRIBUTING.md) for hot reload. The remaining Windows commands use PowerShell at the project root. Use a shell without provider credentials or deployment variables. On POSIX, substitute `.venv/bin/python` and `.venv/bin/ruff`. Use a local Chrome installation.

```powershell
uv sync --locked --all-extras
npm ci --ignore-scripts
npm run lint
npm run typecheck
npm run build
.\.venv\Scripts\ruff.exe check engine tests desktop scripts examples
.\.venv\Scripts\ruff.exe format --check engine tests desktop scripts examples
.\.venv\Scripts\python.exe scripts/check_source.py
.\.venv\Scripts\python.exe -m pytest -q --cov=engine
npm run test:e2e
.\.venv\Scripts\python.exe -m pytest -q -s tests/mail_browser.py
```

The browser suite creates a separate temporary installation on port 7797. It never requires a production account. For a visual review or performance sample, run the following in a new terminal.

```powershell
.\.venv\Scripts\python.exe tests/browser_server.py 7796
```

In another terminal, run the checks. Inspect `.cache/inspection/report.json`, the matching PNGs and `.cache/performance.json`. Stop the temporary installation with Ctrl+C when finished.

```powershell
$env:BASE_URL = "http://127.0.0.1:7796"
$env:FULL = "1"
node scripts/inspect.mjs
node scripts/measure.mjs
```

The [test record](../../TEST_REPORT.md) separates opt-in public reads and local model tests from the ordinary suite. The [mail lab](../research/mail-check.md) uses a controlled local peer.

### Check dependencies and a deployment

The Python audit below uses the exported runtime, including desktop and PostgreSQL extras. Package audits query external registries. The notice check compares the installed package text, so run it with the same extras and platform used to collect the notices. Review any platform differences before committing a regeneration.

```powershell
New-Item -ItemType Directory -Force -Path .cache | Out-Null
uv export --frozen --no-hashes --all-extras --no-dev -o .cache/deps.txt | Out-Null
.\.venv\Scripts\python.exe -m pip_audit -r .cache/deps.txt --disable-pip --no-deps
npm audit
.\.venv\Scripts\python.exe scripts/notices.py --check
.\.venv\Scripts\python.exe tests/docker_smoke.py
.\.venv\Scripts\python.exe tests/docker_smoke.py --postgres --https
```

The Docker checks create disposable projects on loopback and remove their own test volumes after verifying recovery. They can run alongside the local preview.

## Produce the desktop artifacts

Use the [Windows and macOS instructions](desktop.md) and [Debian builder](linux-desktop.md) for prerequisites. Build the web export first. These commands produce both Windows variants on Windows x64, then both Debian variants in Linux containers on the same host.

```powershell
.\.venv\Scripts\python.exe scripts/build_desktop.py
.\.venv\Scripts\python.exe scripts/build_desktop.py --onefile
.\.venv\Scripts\python.exe scripts/smoke_desktop.py release/Reachly-0.2.0-windows-amd64.zip release/Reachly-0.2.0-windows-amd64-portable.exe
.\.venv\Scripts\python.exe desktop/linux/build.py
.\.venv\Scripts\python.exe scripts/distribution.py --check-binaries
```

The Windows builds share an intermediate spec file. Run them in sequence. The Debian builder installs and checks both forms before copying artifacts into `release/`. A native macOS package still needs a Mac, signing and validation.

## Assemble the local release

Work in a clean Git checkout with the intended release commit checked out. The [media guide](../launch/README.md) explains the recording and artwork. Rebuild the web export and desktop artifacts if their inputs change. Each platform has toolchain-specific metadata and signing requirements. A matching checksum confirms file identity against a trusted digest and says nothing about a publisher’s identity.

```powershell
.\.venv\Scripts\python.exe scripts/distribution.py
.\.venv\Scripts\python.exe scripts/distribution.py --verify
node scripts/check_start_page.mjs
Get-FileHash -Algorithm SHA256 release/Reachly-0.2.0-windows-amd64-portable.exe
```

For a source-only build in a clean checkout, use `scripts/distribution.py --source` before assembling a full release. For page design work, use `scripts/distribution.py --preview-page` and `node scripts/check_start_page.mjs --preview`. An extracted ZIP has no Git history. It can run, test and build the product, but the archive step requires a repository.

The full output includes the four desktop packages, Linux checksums, source archive, launch kit, MP4, offline start page, `manifest.json` and `SHA256SUMS.txt`. The manifest identifies the source commit. The assembly script has no upload step. Review [remaining release gates](../../RELEASE_CHECKLIST.md) before distributing anything.
