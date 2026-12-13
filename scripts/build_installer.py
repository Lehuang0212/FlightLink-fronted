"""Build the Windows x64 single-file Setup executable and SHA256SUMS for release."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

from release_version import checked_version

ROOT = Path(__file__).resolve().parents[1]
DIST_BUNDLE = ROOT / "dist" / "FlightLinkDesktop"
RELEASE_DIR = ROOT / "dist" / "release"
ISS_PATH = ROOT / "packaging" / "flightlink_installer.iss"


def find_iscc() -> Path:
    candidates = [
        shutil.which("iscc"),
        shutil.which("ISCC"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return Path(cand)
    raise FileNotFoundError("Inno Setup 6 compiler (ISCC.exe) not found.")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def main() -> int:
    version = checked_version(ROOT)
    tag = sys.argv[1] if len(sys.argv) > 1 else f"FlightLinkDesktop-v{version}"
    if len(sys.argv) > 2 and sys.argv[2] != version:
        raise ValueError(f"Installer version must match project version {version}")

    if not (DIST_BUNDLE / "FlightLinkDesktop.exe").is_file():
        raise FileNotFoundError(
            f"Portable bundle missing at {DIST_BUNDLE}. Run scripts/build_windows.py first."
        )

    iscc = find_iscc()
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Compiling installer with {iscc} (tag={tag}, version={version}) ...")
    subprocess.run(
        [
            str(iscc),
            f"/DMyReleaseTag={tag}",
            f"/DMyAppVersion={version}",
            str(ISS_PATH),
        ],
        cwd=str(ROOT),
        check=True,
    )

    setup_exe = RELEASE_DIR / f"{tag}-Setup.exe"
    assert setup_exe.is_file(), f"Expected installer missing: {setup_exe}"

    portable_base = RELEASE_DIR / f"{tag}-win64-portable"
    portable_zip = Path(shutil.make_archive(str(portable_base), "zip", root_dir=str(DIST_BUNDLE.parent), base_dir=DIST_BUNDLE.name))
    assert portable_zip.is_file(), f"Expected portable zip missing: {portable_zip}"

    setup_digest = sha256_file(setup_exe)
    zip_digest = sha256_file(portable_zip)
    exe_digest = sha256_file(DIST_BUNDLE / "FlightLinkDesktop.exe")
    checksums = RELEASE_DIR / f"SHA256SUMS-{tag}.txt"
    checksums.write_text(
        f"{setup_digest}  {setup_exe.name}\n"
        f"{zip_digest}  {portable_zip.name}\n"
        f"{exe_digest}  FlightLinkDesktop.exe\n",
        encoding="utf-8",
    )

    print(f"Installer built : {setup_exe} ({setup_exe.stat().st_size / (1024 * 1024):.2f} MiB)")
    print(f"Portable built  : {portable_zip} ({portable_zip.stat().st_size / (1024 * 1024):.2f} MiB)")
    print(f"Setup SHA-256   : {setup_digest}")
    print(f"Zip SHA-256     : {zip_digest}")
    print(f"EXE SHA-256     : {exe_digest}")
    print(f"Checksums file  : {checksums}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
