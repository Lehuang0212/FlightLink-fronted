"""Validate installer and Windows resource literals against the project version."""

from pathlib import Path
import tomllib


def checked_version(root: Path) -> str:
    version = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    numbers = tuple(map(int, version.split("."))) + (0,)
    expected = {
        "src/flightlink_desktop/__init__.py": [f'__version__ = "{version}"'],
        "packaging/flightlink_installer.iss": [
            f'#define MyAppVersion "{version}"',
            f'#define MyReleaseTag "FlightLinkDesktop-v{version}"',
            f'#define MyAppDisplayName "FlightLink Desktop V{version}"',
        ],
        "packaging/version_info.txt": [
            f"filevers={numbers}", f"prodvers={numbers}",
            f"StringStruct('FileDescription', 'FlightLink Desktop V{version}')",
            f"StringStruct('ProductName', 'FlightLink Desktop V{version}')",
            f"StringStruct('ProductVersion', '{version}')",
            f"StringStruct('FileVersion', '{version}.0')",
        ],
    }
    for path, literals in expected.items():
        content = (root / path).read_text("utf-8")
        for value in literals:
            if value not in content:
                raise ValueError(f"Version mismatch in {path}, expected {value}")
    return version
