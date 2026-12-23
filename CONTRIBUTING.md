# Build a small part of Reachly

Start in the sample workspace. Pick a task you tried and describe the moment you got stuck. A short reproduction with a fictional company is more useful than a large database dump. For a suspected vulnerability, follow [private reporting](SECURITY.md).

## Get the platform checkout

This preview is on `build/reachly-platform` in a local clone. The original [landing repository](https://github.com/maximally0/reachly-landing) contains the starting website. Use the extracted platform source ZIP or clone an existing local checkout. For example, from the folder that contains a local `reachly` checkout, run

```sh
git clone --no-hardlinks --branch build/reachly-platform ./reachly reachly-dev
cd reachly-dev
git switch -c fix/my-change
```

In a source ZIP there is no Git metadata. Use a fresh development repository for your edits and keep secrets and runtime state outside it. Read [AGENTS.md](AGENTS.md) before modifying Next.js and the [architecture notes](docs/architecture/architecture.md) before modifying the worker.

## Run it

Use Node 22, npm, uv and a current Chrome installation. Python 3.13 is selected by the project. Use a new shell with no production `REACHLY_*` variables. From the project root, choose the path that matches your task.

**One process for a product check**

```sh
uv run --locked python scripts/start.py
```

Open [the workspace](http://127.0.0.1:7788/app/). Use **Explore the demo** with simulated messages. Stop with Ctrl+C.

**Hot reload for interface work**

Install the lockfiles once. The default Python environment includes the developer dependencies. The PostgreSQL and desktop extras are optional.

```sh
uv sync --locked
npm ci --ignore-scripts
```

Start the engine in a new development directory outside the checkout. Keep the terminal open. On macOS or Linux use

```sh
REACHLY_DEV=1 REACHLY_DATA="$HOME/.reachly-dev" uv run --locked python -m engine serve
```

On Windows PowerShell use

```powershell
$env:REACHLY_DEV = '1'
$env:REACHLY_DATA = Join-Path $env:LOCALAPPDATA 'ReachlyDev'
uv run --locked python -m engine serve
```

In a second terminal at the same root run `npm run dev`. Open [the development interface](http://127.0.0.1:3777/app). Its API rewrite targets port 7788. Use `127.0.0.1` consistently. Restart the engine after Python changes. Keep the development override off production hosts.

## Verify a change

Run these commands from a clean terminal. Stop Next dev before building. The e2e suite runs the export against its own disposable installation on 7797. Do not reuse a production database for tests.

```sh
uv run --locked ruff check engine tests examples scripts desktop
uv run --locked ruff format --check engine tests examples scripts desktop
uv run --locked python -m pytest -q
npm run lint
npm run typecheck
npm run build
npm run test:e2e
```

Playwright uses installed Chrome by default. A local Chromium distribution can be used with `npx playwright install chromium` and the environment variable `BROWSER_CHANNEL=chromium`. The isolated tests have no reason to send real mail. Chrome and the runtime need permission to open loopback sockets.

For a visual pass run `uv run --locked python tests/browser_server.py 7796` in one terminal, then this in a second terminal. On Windows set each variable using `$env:NAME = 'value'` before running the node command.

```sh
BASE_URL=http://127.0.0.1:7796 FULL=1 node scripts/inspect.mjs
```

Read the JSON report and inspect the images in `.cache/inspection/`. Check keyboard-only operation, focus after dialogs, contrast, reduced motion, translations with longer words and touch reflow. On your own system, run a screen reader and describe the browser and version used. Screenshots must be fictional and clearly identified. The [review notes](docs/security-accessibility.md) explain what automation misses.

For changes to dependencies, update only the affected lockfile, verify licenses, regenerate `uv run --locked python scripts/notices.py` and check the output with `--check`. Run `npm audit` and audit the exported Python runtime dependencies. For container changes use [the deployment procedure](docs/architecture/deploy.md). For package builds use [the desktop guide](docs/architecture/desktop.md). Check [the test report](TEST_REPORT.md) for optional provider tests.

## Good first issues

These are suggested tasks. The [label definitions](.github/labels.json) are ready for import by an authorized maintainer.

- **Workflow gallery** · Add a manual template for a specialist industry. Include a false branch and explain the conditions. [Template guide](public/templates/README.md)
- **Evidence coverage** · Add a fixture for a publicly licensed, non-English company page. Verify that unknown fields stay empty and the page language survives extraction.
- **Accessibility** · Document one full keyboard and screen-reader journey, with browser and OS versions, and add a regression test for the first point of confusion.
- **Developer experience** · Add a new [directory adapter example](docs/architecture/extensions.md) that handles a licensed data format and records each field's source.

## Before opening a pull request

Keep the change small enough to explain. Include what failed, how to reproduce it, what changed, how you verified it and what you could not test. Show wide and narrow screenshots when the UI changes. Update the relevant web guide as well as the source docs.

Use explicit schemas and parameterized queries. Keep network calls outside database transactions. Never hand untrusted HTML to the renderer or a model with tools. Templates cannot contain leads, credentials or active sending permission. Preserve both review and preflight boundaries. Use read-only fixtures or a local test transport. Include the origin and license for any new asset, data or code. Only contribute material you may share under the applicable [license](LICENSE).

By participating you agree to our [code of conduct](CODE_OF_CONDUCT.md).
