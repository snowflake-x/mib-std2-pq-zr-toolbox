#!/usr/bin/env python3
"""Package a committed Toolbox tree only. No working-directory files or vehicle data."""
from hashlib import sha1, sha256
from io import BytesIO
from pathlib import Path
import gzip
import re
import subprocess
import sys
import tarfile
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = "cpu/onlineservices/1/default/"
ESD = "tsd/etc/persistence/esd/"
FILE = re.compile(r'FileName = "/([^"]+)"\s+FileSize = "(\d+)"\s+Checksum = "([0-9a-f]{40})"')
CONTENTS = ("cpu", "custom", "toolbox", "metainfo2.txt", "install.sh", "LICENSE", "README.md",
            "backup/Backups will be placed here", "dump/Dumps will be placed here",
            "tools/offroad/README.md", "tools/offroad/PQ-Offroad-P0478T.zip",
            "tools/firmware-diff/README.md", "tools/offroad/VERSION")


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def check(files):
    tag = files["tools/offroad/VERSION"].decode("ascii").strip()
    for name in files:
        parts = name.lower().split("/")
        require(not {"firmware", "stock"}.intersection(parts) and
                not parts[-1].endswith((".tar.gz", ".7z", "-sd.zip")),
                f"Unexpected firmware payload in Toolbox: {name}")
    for root in (DIRECTORY, "toolbox/gem/" + DIRECTORY):
        main = files[root + ESD + "mibstd2-main.esd"].decode("ascii")
        require(f'Toolbox {tag}"' in main and
                re.findall(r"^# Version:\s*(\S+)", main, re.M) == [tag[1:]],
                f"Toolbox menu or system info version differs from {tag} in {root}")
        manifest = files[root + "hashes.txt"].decode("ascii")
        listed = FILE.findall(manifest)
        paths = {root + item[0] for item in listed}
        expected = {name for name in files if name.startswith(root + "tsd/")}
        require(len(listed) == len(paths) and paths == expected, f"Invalid manifest in {root}: {paths ^ expected}")
        for path, size, digest in listed:
            content = files[root + path]
            require(len(content) == int(size) and sha1(content).hexdigest() == digest, root + path)
        print(f"Verified {len(paths)} entries in {root}hashes.txt")
        for screen in ("mibstd2-hmipatches.esd", "mibstd2-firmware-diff.esd"):
            menu = files[root + ESD + screen].decode()
            for script in re.findall(r'"/tsd/etc/persistence/esd/scripts/([^"]+)"', menu):
                require(root + ESD + "scripts/" + script in files, script)
        for name in ("mibstd2-hmipatches.esd", "scripts/activate_offroad.sh",
                     "mibstd2-firmware-diff.esd", "scripts/firmware_diff.sh",
                     "scripts/deactivate_offroad.sh", "scripts/util_offroad.sh"):
            require(files[root + ESD + name] == files[DIRECTORY + ESD + name], name)

    with ZipFile(BytesIO(files["toolbox/utils/FirmwareDiff.jar"])) as jar:
        require(jar.testzip() is None, "Corrupt firmware comparison JAR")
        require("pq/diff/FirmwareDiff.class" in jar.namelist(), "Missing comparison tool")
        for name in jar.namelist():
            require(name.startswith("pq/diff/") and jar.read(name)[:8] == bytes.fromhex("cafebabe0000002f"), name)

    payload = files["custom/java/PQOffroad.jar.gz"]
    with ZipFile(BytesIO(gzip.decompress(payload))) as jar:
        require(jar.testzip() is None, "Corrupt JAR")
        require("pq/offroad/Activator.class" in jar.namelist(), "Missing activator")
        for name in jar.namelist():
            require(name.startswith("pq/offroad/") and jar.read(name)[:8] == bytes.fromhex("cafebabe0000002f"), name)
    with ZipFile(BytesIO(files["tools/offroad/PQ-Offroad-P0478T.zip"])) as addon:
        require(addon.read("PQOffroad.jar.gz") == payload, "Stale SD package")
        require(addon.read("toolbox.sh") == files[DIRECTORY + ESD + "scripts/util_offroad.sh"], "Stale launcher")
    require("toolbox.sh" not in files, "Unexpected root script")


def package(output):
    source = subprocess.check_output(["git", "archive", "--format=tar", "HEAD", "--", *CONTENTS], cwd=ROOT)
    files = {}
    with tarfile.open(fileobj=BytesIO(source)) as tree:
        for entry in tree:
            if entry.isdir():
                continue
            require(entry.isfile(), f"Unsupported entry {entry.name}")
            files[entry.name] = tree.extractfile(entry).read()
    require(set(CONTENTS[3:]) <= files.keys(), "Missing Toolbox files")
    check(files)
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / "MIBSTD2_Toolbox-PQ-P0478T.zip"
    # Fixed dates and stored entries keep the published SHA identical on macOS and Linux.
    with ZipFile(artifact, "w") as archive:
        for path, data in sorted(files.items()):
            info = ZipInfo(path)
            info.external_attr = (0o100755 if path.endswith(".sh") else 0o100644) << 16
            archive.writestr(info, data)
    with ZipFile(artifact) as archive:
        require(archive.testzip() is None, "Corrupt SD package")
        require({name: archive.read(name) for name in archive.namelist()} == files, "Changed bytes")
    line = f"{sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}"
    artifact.with_suffix(".zip.sha256").write_text(line + "\n")
    print(line)


if __name__ == "__main__":
    package(Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT / "dist")
