# Linux desktop for Debian 13

[Download the Debian installer](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-amd64.deb) · [Portable archive](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-x86_64.tar.gz) · [Checksums](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-SHA256SUMS.txt)

This preview targets **Debian 13 (Trixie), x86-64** with a graphical desktop. Choose the Debian installer for an applications-menu shortcut and automatic library dependencies. Choose the archive to keep the application in your home folder.

Both builds contain the same Reachly program, CPython 3.13, Python dependencies, PyGObject bridge and compiled interface. You can run the app without Python, Node.js or Docker installed. GTK 3 and WebKitGTK 4.1 come from Debian. Keep those libraries up to date through the system package manager.

## Install

Use only packages from a source you trust. The preview files are unsigned. The matching checksum list detects an incomplete download. To verify a download's origin, compare its checksum with a copy obtained through a separate trusted channel.

Place the installer or archive and checksum file in the same directory. From that directory run the following command.

```sh
sha256sum --check --ignore-missing Reachly-0.2.0-linux-SHA256SUMS.txt
```

### Debian installer

Open `Reachly-0.2.0-linux-amd64.deb` in your package installer and confirm that you want to install Reachly and its dependencies. If the desktop has no local package installer, use the following command from the directory that contains the download.

```sh
sudo apt install ./Reachly-0.2.0-linux-amd64.deb
```

Open **Reachly** from the applications menu as your usual desktop user. The installed program is `/opt/reachly/Reachly`. It only runs while the window is open. The installer defines no system service, login startup task or privileged helper.

### Portable archive

Open `Reachly-0.2.0-linux-x86_64.tar.gz` with your archive manager. Extract the entire Reachly directory into a new private folder under your home directory. Leave `_internal` next to the executable. Use a location where your account may run programs.

The portable archive uses the same Debian libraries as the installer. An administrator can install the required packages once with the following command.

```sh
sudo apt install gir1.2-gtk-3.0 gir1.2-webkit2-4.1 gir1.2-girepository-2.0 libgirepository-1.0-1 librsvg2-common libsqlite3-0 libssl3t64 libreadline8t64 libncursesw6 libuuid1 libatomic1 libbz2-1.0 liblzma5 libffi8 libzstd1 zlib1g ca-certificates
```

Open the extracted **Reachly** executable. If your file manager does not launch programs directly, open a terminal in the extracted directory and run `./Reachly`. Run the application as your normal user. The Debian package also declares the system C runtime `libc6 (>= 2.41)`. Debian resolves the native dependencies of [WebKitGTK](https://packages.debian.org/trixie/gir1.2-webkit2-4.1), [GTK 3](https://packages.debian.org/trixie/gir1.2-gtk-3.0), and the [SVG icon loader](https://packages.debian.org/trixie/librsvg2-common).

## First launch and storage

Start with **Explore the demo** for fictional companies and simulated messages. Create a separate workspace for real data. Save the workspace ID and passphrase in a password manager. There is no hosted recovery service.

The application serves its interface on the local loopback device. It prefers `127.0.0.1:7789` and automatically selects an unused port if necessary. The worker stops when you close the window. Eligible queued work can resume at the next launch. Pause live campaigns before closing if you need them to stay paused.

A second copy cannot start a worker on the same desktop store. The system frees the lock when Reachly exits, even after a crash. Leave the empty `desktop.lock` file in place.

Both package formats use the same data directory. The default is `~/.local/share/reachly`. With `XDG_DATA_HOME` configured, it is `$XDG_DATA_HOME/reachly`. Use only one running copy at a time.

- **Back up** by closing Reachly and saving `reachly.sqlite3` and any database sidecar files to encrypted storage. Preserve `vault.key` in separate protected storage. Keep both. The original key is needed to read stored credentials.
- **Update** by backing up, closing the previous app and installing the newer Debian package, or extracting the new portable version to a separate folder. Check sign-in and existing records before restarting live campaigns.
- **Uninstall** through the package manager for the Debian installation, or remove the extracted application folder for the portable installation. The user data directory is separate. Keep it if you plan to reinstall.
- **Diagnose startup** by launching from a terminal in your graphical login session. Check the listed libraries and installed updates. If a message reports a missing or mismatched vault, restore the original key. Keep WebKit sandboxing and the operating system's application protections enabled.

## Build from a checkout

Maintainers need a working Next build environment, a local Linux Docker engine with Buildx and Python 3.11 or later for the driver. No native Linux installation on the host is needed when Docker Desktop runs Linux containers. Use the repository root.

```sh
npm ci
npm run build
python3 desktop/linux/build.py
```

On Windows, replace the final command with `.venv\Scripts\python.exe desktop/linux/build.py` or use a compatible `python` executable. After refreshing the UI, rerun the last two commands. The driver uses the current `out/` export, checks the packaged route files against the checkout and retains only verified products under `release/`.

| Output | Purpose |
| --- | --- |
| `release/Reachly-0.2.0-linux-amd64.deb` | Native Debian package with an applications-menu entry. |
| `release/Reachly-0.2.0-linux-x86_64.tar.gz` | Extractable application with the same runtime. |
| `release/Reachly-0.2.0-linux-SHA256SUMS.txt` | SHA-256 file checksums for both artifacts. |
| `.cache/linux/checks/` | Smoke reports for both packages, installed package versions and native library resolution. |

The [Linux Dockerfile](../../desktop/linux/Dockerfile) pins the Python and Debian image digests, uses the checked-in `uv.lock` with the desktop extra and preserves the Debian PyGObject source package. Its [PyInstaller specification](../../desktop/linux/Reachly.spec) builds the shared [desktop launcher](../../desktop/launcher.py). System libraries stay with the distribution. The replaceable [PyGObject bridge](https://packages.debian.org/source/trixie/pygobject) is staged separately alongside its notices and corresponding source. The application directory includes `LICENSE`, `THIRD_PARTY_NOTICES.txt` and `licenses/`.

The [smoke test](../../desktop/linux/smoke.sh) installs the Debian package, extracts the portable archive and compares the payloads. It checks native dependencies and starts each real executable as a non-root user in an isolated Debian 13 image without a Python installation. A private D-Bus session and Xvfb provide the graphical environment. The test uses software rendering and loopback with external networking disabled. It checks that a second copy cannot obtain the data lock, opens the demo, submits sample discovery, saves one company and waits for its research evidence before closing. Test data uses temporary storage.

The 0.2.0 preview passed on x86-64 with Debian glibc 2.41, GTK 3.24.49, WebKitGTK 2.54.5 and librsvg 2.60.0. Both the installed and extracted executables showed 10 sample results. The release includes CPython 3.13.18, pywebview 6.2.1 and PyGObject 3.50.0. The package-specific `LINUX_RUNTIME.txt` also lists direct native library references. The system library versions recorded here describe the test environment. Continue applying Debian security updates.

This checks Linux application behavior in a virtual X11 session. A physical desktop, a native Wayland session, other distributions, ARM hardware and live mail delivery require separate verification. The Debian maintainer field uses a local placeholder. Replace it with a verified contact before signing or distributing an official package.
