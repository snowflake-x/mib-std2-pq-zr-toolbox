"""Separate read-only local firmware from derived build and analysis files."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIRMWARE = ROOT / "firmware"


def output_path(path):
    """Reject direct and indirect writes before opening or creating an output."""
    path = Path(path)
    for candidate in (path.absolute(), path.resolve()):
        for parent in (candidate, *candidate.parents):
            if parent == FIRMWARE or (parent.exists() and FIRMWARE.exists() and parent.samefile(FIRMWARE)):
                raise ValueError(f"Read-only firmware directory. Choose another output path: {path}")
    return path


WORK = output_path(ROOT / ".firmware-work")
