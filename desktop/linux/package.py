"""Assemble a Debian package and portable archive in the isolated Linux builder."""

import hashlib
import shutil
import subprocess
import sys
import tarfile
from importlib.metadata import distribution, version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LINUX = ROOT / "desktop/linux"
STAGE = Path("/payload")
BUNDLE = STAGE / "opt/reachly"
BRIDGE = Path("/bridge")
OUTPUT = Path("/packages")

# Each GUI component remains managed by Debian. List Python's dynamic dependencies
# explicitly so a minimal desktop need not already have any Python tools installed.
RUNTIME = (
    "gir1.2-gtk-3.0",
    "gir1.2-webkit2-4.1",
    "gir1.2-girepository-2.0",
    "libgirepository-1.0-1",
    "librsvg2-common",
    "libsqlite3-0",
    "libssl3t64",
    "libreadline8t64",
    "libncursesw6",
    "libuuid1",
    "libatomic1",
    "libbz2-1.0",
    "liblzma5",
    "libffi8",
    "libzstd1",
    "zlib1g",
    "ca-certificates",
)


def stage(source: Path, target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def notices():
    notices = BUNDLE / "licenses"
    stage(ROOT / "LICENSE", BUNDLE / "LICENSE")
    stage(Path(sys.base_prefix) / "lib/python3.13/LICENSE.txt", notices / "CPython.txt")
    stage(BRIDGE / "unpacked/usr/share/doc/python3-gi/copyright", notices / "PyGObject.txt")
    for name in ("LGPL-2.1", "LGPL-2", "GPL-2"):
        stage(Path("/usr/share/common-licenses") / name, notices / name)
    for source in (BRIDGE / "source").glob("pygobject_*"):
        stage(source, notices / "PyGObject-source" / source.name)
    if not list((notices / "PyGObject-source").glob("*.orig.tar.*")):
        raise RuntimeError("Missing PyGObject source archive")
    for item in distribution("pyinstaller").files:
        if item.name in ("COPYING.txt", "COPYING.rst", "LICENSE", "LICENSE.txt") and "dist-info" in str(
            item
        ):
            stage(item.locate(), notices / ("PyInstaller-" + item.name))
    with (BUNDLE / "THIRD_PARTY_NOTICES.txt").open("x", encoding="utf-8") as stream:
        stream.write(
            "Reachly Linux supplement\n\n"
            f"This package uses CPython {sys.version.split()[0]} with the license in licenses/CPython.txt.\n"
            "See licenses/PyInstaller-COPYING.txt for the bootloader terms.\n\n"
            "PyGObject 3.50.0, Debian python3-gi 3.50.0-4+b1\n"
            "The replaceable gi package in _internal is distributed unmodified.\n"
            "See licenses/PyGObject.txt, licenses/LGPL-2.1 and licenses/PyGObject-source/.\n"
            "Source package https://packages.debian.org/source/trixie/pygobject\n\n"
            "The project-wide inventory below was generated on Windows. It includes other\n"
            "builds, their CPython versions and optional tools absent from this Linux bundle.\n\n"
        )
        stream.write((ROOT / "docs/research/THIRD_PARTY_NOTICES.txt").read_text(encoding="utf-8"))


def native_libraries():
    binaries = [BUNDLE / "Reachly", *BUNDLE.rglob("*.so*")]
    details = subprocess.check_output(["objdump", "-p", *binaries], text=True)
    names = sorted({row.split()[1] for row in details.splitlines() if row.strip().startswith("NEEDED ")})
    if "libc.so.6" not in names:
        raise RuntimeError("Unable to read native library requirements")
    return "\n".join(names)


def assemble(app_version):
    shutil.copytree("/frozen", BUNDLE, symlinks=True)
    shutil.copytree(BRIDGE / "unpacked/usr/lib/python3/dist-packages/gi", BUNDLE / "_internal/gi")
    for route in ("app", "docs", "gallery"):
        if not (ROOT / "out" / route / "index.html").is_file():
            raise RuntimeError("Run npm run build before packaging")
    shutil.copytree(ROOT / "out", BUNDLE / "_internal/out")
    stage(LINUX / "START_HERE.txt", BUNDLE / "START_HERE.txt")
    notices()
    runtime = (
        f"Reachly {app_version} for Debian 13 on Linux x86-64\n\n"
        f"Bundled CPython {sys.version.split()[0]}, pywebview {version('pywebview')}, "
        f"PyInstaller {version('pyinstaller')} and PyGObject 3.50.0.\n"
        "Use a graphical session as your usual desktop user.\n"
        "The Debian installer declares its dependencies. To prepare the system for\n"
        "the portable archive, ask your system administrator to install these packages.\n\n"
        f"sudo apt install {' '.join(RUNTIME)}\n\n"
        "Keep Debian's GTK 3 and WebKitGTK 4.1 libraries updated.\n"
        "Open a terminal in the extracted Reachly directory and run ./Reachly\n"
        "if your file manager does not launch executables directly.\n\n"
        "Direct ELF library references from the executable and extension modules\n"
        "(GTK and WebKitGTK also load dynamically through the GI bridge)\n\n"
        f"{native_libraries()}\n"
    )
    (BUNDLE / "LINUX_RUNTIME.txt").write_text(runtime, encoding="utf-8")
    stage(
        LINUX / "org.reachly.Reachly.desktop",
        STAGE / "usr/share/applications/org.reachly.Reachly.desktop",
    )
    stage(
        ROOT / "src/app/icon.svg",
        STAGE / "usr/share/icons/hicolor/scalable/apps/org.reachly.Reachly.svg",
    )
    copyright_file = STAGE / "usr/share/doc/reachly/copyright"
    stage(ROOT / "LICENSE", copyright_file)
    with copyright_file.open("a", encoding="utf-8") as stream:
        stream.write(
            "\nBundled third-party components retain their own licenses. See\n"
            "/opt/reachly/THIRD_PARTY_NOTICES.txt and /opt/reachly/licenses/.\n"
        )
    installed = sum((p.stat().st_size + 1023) // 1024 for p in STAGE.rglob("*") if p.is_file())
    (STAGE / "DEBIAN").mkdir()
    (STAGE / "DEBIAN/control").write_text(
        f"Package: reachly\nVersion: {app_version}\nArchitecture: amd64\n"
        "Maintainer: Reachly contributors <202912163+maximally0@users.noreply.github.com>\n"
        "Homepage: https://github.com/maximally0/reachly\n"
        "Bugs: https://github.com/maximally0/reachly/issues\n"
        "Section: net\nPriority: optional\n"
        f"Installed-Size: {installed}\n"
        f"Depends: libc6 (>= 2.41), {', '.join(RUNTIME)}\n"
        "Description: Reachly desktop workspace\n"
        " Research prospects, review drafts and manage outreach on this computer.\n"
        " Includes a local application server and a background worker.\n",
        encoding="utf-8",
    )


def main():
    sys.path.insert(0, str(ROOT))
    from engine import __version__

    assemble(__version__)
    OUTPUT.mkdir()
    label = "Reachly-" + __version__ + "-linux-"
    native = OUTPUT / (label + "amd64.deb")
    portable = OUTPUT / (label + "x86_64.tar.gz")
    subprocess.run(
        [
            "dpkg-deb",
            "--root-owner-group",
            "--threads-max=2",
            "-Zxz",
            "-z4",
            "--build",
            str(STAGE),
            str(native),
        ],
        check=True,
    )
    with tarfile.open(portable, "w:gz", compresslevel=6) as archive:
        archive.add(BUNDLE, arcname="Reachly")
    with (OUTPUT / (label + "SHA256SUMS.txt")).open("x", encoding="ascii") as report:
        for item in (native, portable):
            with item.open("rb") as file:
                report.write(f"{hashlib.file_digest(file, 'sha256').hexdigest()}  {item.name}\n")
            print(item.name, item.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
