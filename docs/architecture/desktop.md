# Install Reachly on a computer

The desktop app includes the web interface, a private local server, SQLite, the worker and the Python runtime. Reachly prevents a second desktop copy from starting another worker in the same folder. If you see an “already running” message, return to the open window or wait a few seconds for it to finish closing. Closing the window stops the worker. Keep it open for scheduled jobs or use [a self-hosted server](deploy.md) for continuous operation.

## Choose a build

[Windows portable EXE](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-windows-amd64-portable.exe) · [Windows ZIP](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-windows-amd64.zip) · [Debian installer](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-amd64.deb) · [Linux archive](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-x86_64.tar.gz) · [Checksums](https://github.com/maximally0/reachly/releases/download/v0.2.0/SHA256SUMS.txt)

**Windows x64** · On a machine with Microsoft Edge WebView2, open the portable EXE or extract the entire ZIP and open `Reachly.exe` inside it. The single-file program unpacks into a temporary folder at launch. The folder version starts without that extraction step. Never separate the executable from its `_internal` directory. Check the SHA-256 list before opening. Unsigned previews can trigger operating system warnings. Do not weaken system security to run an unknown binary. If WebView2 is missing, obtain [Microsoft's runtime](https://developer.microsoft.com/microsoft-edge/webview2/).

**Debian 13 x86-64** · Use the Debian installer or user-local archive. Both use the system GTK 3 and WebKitGTK 4.1 libraries. The [Linux instructions](linux-desktop.md) include dependencies, desktop integration and troubleshooting.

**macOS** · Use the [browser installation](../../README.md#install) for now. A macOS build needs a Mac. This preview includes the build recipe but no verified macOS binary or notarization.

The initial window opens the same **Welcome to Reachly** screen on all supported paths. Select **Explore the demo** for an isolated simulation or **Create a workspace** to start with empty lists. Save your ID and passphrase in a password manager. View the [first campaign walkthrough](../first-campaign.md).

## Where the data lives

| Installation | Directory |
| --- | --- |
| Windows desktop | `%LOCALAPPDATA%\Reachly\Data` |
| Linux desktop | `$XDG_DATA_HOME/reachly` or `~/.local/share/reachly` |
| macOS recipe | `~/Library/Application Support/Reachly` |
| Source web server | `~/.reachly` unless `REACHLY_DATA` is set |

The desktop process binds only to `127.0.0.1`, usually port 7789. It can choose another available port. It clears inherited server settings, uses a private webview profile and exposes no native command bridge. Each desktop installation uses a separate data directory from the source server and Docker. Signing into a different installation will not retrieve those records.

For a cold backup, wait for mail to finish, close Reachly completely and copy the entire data directory to an encrypted location. The key in `vault.key` is required to use the provider secrets in `reachly.sqlite3`. Keep a second protected copy of that key. Do not leave the data directory in public sync storage. To recover, preserve your original directory, use a new empty target with the same owner and restore the matching files together. Verify the installation offline and reconcile outstanding jobs before allowing network access. Replacing the program files leaves this data in place.

## Build from a platform checkout

Build for the target host. Use Node 22 and uv. Windows build commands from PowerShell follow.

```powershell
npm ci --ignore-scripts
npm run build
uv sync --locked --all-extras
.\.venv\Scripts\python.exe scripts/build_desktop.py
.\.venv\Scripts\python.exe scripts/build_desktop.py --onefile
.\.venv\Scripts\python.exe scripts/smoke_desktop.py release/Reachly-0.2.0-windows-amd64.zip release/Reachly-0.2.0-windows-amd64-portable.exe
```

The smoke harness uses an isolated data directory. It verifies exclusive access to the store, opens the native renderer, enters a fictional workspace, searches for companies, saves one and displays the research sources. It never uses a personal mailbox. Both build variants share file names in the intermediate build directory, so run them in sequence.

For Debian artifacts use `uv run --locked python desktop/linux/build.py` after the web build, with a running Linux Docker engine. See [the Linux guide](linux-desktop.md) for details.

On a Mac, the unverified development recipe uses the native SDK tools in addition to the web and Python toolchains.

```sh
npm ci --ignore-scripts
npm run build
uv sync --locked --extra desktop
.venv/bin/python scripts/build_desktop.py
```

The macOS path in [the builder](../../scripts/build_desktop.py) converts icons, selects the Cocoa backend and calls `hdiutil`. Verify on the target architecture, test the webview and downloads, sign the app and notarize the disk image before any distribution. This project has no signing identities or automated uploads.
