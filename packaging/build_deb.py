#!/usr/bin/env python3
"""Build the Mancer Mouse Linux desktop package without installing it."""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_NAME = "mancer-mouse-linux"
VERSION = "0.1.0-2"
ARCHITECTURE = "all"


def install_file(source, destination, mode=0o644):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    destination.chmod(mode)


def build(output_dir):
    if shutil.which("dpkg-deb") is None:
        raise RuntimeError("dpkg-deb não encontrado; use Debian, Ubuntu ou derivada")

    package_files = ROOT / "packaging" / "deb"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{PACKAGE_NAME}_{VERSION}_{ARCHITECTURE}.deb"

    with tempfile.TemporaryDirectory(prefix="mancer-deb-") as temporary:
        package_root = Path(temporary) / "package"
        metadata = package_root / "DEBIAN"
        metadata.mkdir(parents=True)

        install_file(package_files / "control", metadata / "control")
        install_file(package_files / "postinst", metadata / "postinst", 0o755)
        install_file(package_files / "postrm", metadata / "postrm", 0o755)

        app_dir = package_root / "usr" / "lib" / PACKAGE_NAME
        install_file(ROOT / "mancer_gui.py", app_dir / "mancer_gui.py")
        install_file(ROOT / "mancer_ctl.py", app_dir / "mancer_ctl.py")
        install_file(package_files / "bin" / "mancer-mouse-linux", package_root / "usr" / "bin" / "mancer-mouse-linux", 0o755)
        install_file(package_files / "bin" / "mancer-ctl", package_root / "usr" / "bin" / "mancer-ctl", 0o755)
        install_file(package_files / "mancer-mouse-linux.desktop", package_root / "usr" / "share" / "applications" / "mancer-mouse-linux.desktop")
        install_file(
            package_files / "mancer-mouse-linux.svg",
            package_root / "usr" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "mancer-mouse-linux.svg",
        )
        install_file(
            ROOT / "udev" / "99-mancer-mouse.rules",
            package_root / "usr" / "lib" / "udev" / "rules.d" / "99-mancer-mouse.rules",
        )

        documentation = package_root / "usr" / "share" / "doc" / PACKAGE_NAME
        install_file(package_files / "README.md", documentation / "README.md")
        install_file(ROOT / "docs" / "PROTOCOL.md", documentation / "PROTOCOL.md")
        install_file(ROOT / "LICENSE", documentation / "copyright")

        for entry in package_root.rglob("*"):
            if entry.is_dir():
                entry.chmod(0o755)
        package_root.chmod(0o755)

        subprocess.run(
            ["dpkg-deb", "--build", "--root-owner-group", str(package_root), str(output_path)],
            check=True,
        )

    return output_path


def main():
    parser = argparse.ArgumentParser(description="Build the Mancer Mouse Linux .deb package")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "dist",
        help="directory for the generated .deb (default: dist/)",
    )
    args = parser.parse_args()
    try:
        print(build(args.output_dir.resolve()))
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
