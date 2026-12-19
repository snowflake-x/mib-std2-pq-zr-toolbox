"""Build and verify the SD-only add-on and both Toolbox menus."""
from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.firmware_paths import output_path
from offroad.build import CPU, ESD, JAVA, MODULES, ROOT, legacy, put, sync_files
from test_diff import check

JAR = Path("toolbox/utils/FirmwareDiff.jar")
SCRIPT = ESD / "scripts/firmware_diff.sh"
MENU = ESD / "mibstd2-firmware-diff.esd"


def build(tmp, ci):
    if ci:
        flags = ["--release", "8"]
    else:
        api, = MODULES.glob("cpu_j9*/tsd/tmp/j9/lib/jclFoundation11/classes.zip")
        flags = ["-source", "8", "-target", "8", "-bootclasspath", api]
    subprocess.run([JAVA / "javac", "-g:none", "-proc:none", "-Xlint:-options",
                    *flags, "-d", tmp, HERE / "FirmwareDiff.java"], check=True)
    compiled = {p.relative_to(tmp).as_posix(): legacy(p.read_bytes())
                for p in sorted((tmp / "pq/diff").glob("*.class"))}
    if ci:
        payload = (ROOT / JAR).read_bytes()
        with ZipFile(BytesIO(payload)) as jar:
            assert {f: jar.read(f) for f in jar.namelist()} == compiled, "Stale FirmwareDiff.jar"
    else:
        buf = BytesIO()
        with ZipFile(buf, "w") as jar:
            for f, content in compiled.items():
                put(jar, f, content)
        payload = buf.getvalue()
    files = {name: (ROOT / CPU / name).read_bytes() for name in (SCRIPT, MENU)}
    check(tmp, JAVA / "java", payload, files[SCRIPT])
    if not ci:
        (ROOT / JAR).write_bytes(payload)
        sync_files(files)
    else:
        for name, data in files.items():
            assert (ROOT / "toolbox/gem" / CPU / name).read_bytes() == data, name


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    parser = ArgumentParser()
    parser.add_argument("--ci", action="store_true", help="verify without proprietary firmware")
    parser.add_argument("--output", type=Path, default=HERE, help="standalone add-on output folder")
    args = parser.parse_args()
    path = output_path(args.output / "PQ-Firmware-Diff.zip")
    with TemporaryDirectory(prefix="pq-diff-") as tmp:
        build(Path(tmp), args.ci)
    args.output.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as addon:
        put(addon, "toolbox.sh", (ROOT / CPU / SCRIPT).read_bytes())
        put(addon, JAR.as_posix(), (ROOT / JAR).read_bytes())
        put(addon, "Firmware-Diff.txt", (HERE / "README.md").read_bytes())
    print("Built", path)
