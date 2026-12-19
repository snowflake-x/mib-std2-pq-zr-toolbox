#!/usr/bin/env python3
"""Package HEAD, optionally adding the two locally built AAtoKombi JARs."""
from argparse import ArgumentParser
from hashlib import sha1, sha256
from io import BytesIO
from pathlib import Path
import gzip
import re
import subprocess
import sys
import tarfile
from zipfile import ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.firmware_paths import ROOT, output_path

DIRECTORY = "cpu/onlineservices/1/default/"
ESD = "tsd/etc/persistence/esd/"
FILE = re.compile(r'FileName = "/([^"]+)"\s+FileSize = "(\d+)"\s+Checksum = "([0-9a-f]{40})"')
CLIMATE_SCRIPTS = tuple(f"scripts/{action}_climate.sh" for action in ("install", "uninstall", "status", "util"))
CONTENTS = ("cpu", "custom", "toolbox", "metainfo2.txt", "install.sh", "LICENSE", "README.md",
            "backup/Backups will be placed here", "dump/Dumps will be placed here",
            "tools/offroad/README.md", "tools/offroad/PQ-Offroad-P0478T.zip",
            "tools/firmware-diff/README.md", "tools/offroad/VERSION",
            "tools/aatokombi/README.md", "tools/aatokombi/LICENSE.md", "tools/climate/SD.md")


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
        patches = files[root + ESD + "mibstd2-hmipatches.esd"].decode()
        for action in ("install", "uninstall", "status"):
            wrapper = f"scripts/{action}_climate.sh"
            require(patches.count(f'"/{ESD}{wrapper}"') == 1 and
                    files[root + ESD + wrapper].endswith(f"util_climate.sh {action}\n".encode()),
                    f"Invalid Climate menu action: {action}")
        for screen in ("mibstd2-hmipatches.esd", "mibstd2-firmware-diff.esd", "mibstd2-nav.esd"):
            menu = files[root + ESD + screen].decode()
            for script in re.findall(r'"/tsd/etc/persistence/esd/scripts/([^"]+)"', menu):
                path = ESD + "scripts/" + script
                require(root + path in files, script)
                if script == "status_offroad.sh":
                    require(files[root + path] == files[DIRECTORY + path], script)
        for name in (*CLIMATE_SCRIPTS, "mibstd2-hmipatches.esd", "scripts/activate_offroad.sh",
                     "mibstd2-firmware-diff.esd", "scripts/firmware_diff.sh",
                     "scripts/deactivate_offroad.sh", "scripts/util_offroad.sh",
                     "mibstd2-nav.esd", "scripts/activate_aatokombi.sh", "scripts/deactivate_aatokombi.sh",
                     "scripts/util_aatokombi.sh", "scripts/dump_aatokombi_sources.sh",
                     "scripts/export_carlife_log.sh"):
            require(files[root + ESD + name] == files[DIRECTORY + ESD + name], name)

    require(not any(name.lower().endswith((".so", ".jxe", "/mibhmi.jar", "/aatokombi.jar",
                                          "/preparepq.jar", "/gal.delta")) for name in files),
            "Unexpected AAtoKombi binary or firmware in the base package")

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


def add_local_aatokombi(files):
    folder = ROOT / "tools/aatokombi"
    plugin, helper = folder / "AAtoKombi.jar", folder / "PreparePQ.jar"
    require(plugin.is_file() and helper.is_file(), "Build the local pair first. See tools/aatokombi/README.md")
    plugin_data, helper_data = plugin.read_bytes(), helper.read_bytes()
    with ZipFile(BytesIO(plugin_data)) as jar:
        require(jar.testzip() is None and
                all(name.startswith("de/") and name.endswith(".class") for name in jar.namelist()) and
                "de/vw/mib/bap/mqbpq/navsd/functions/ManeuverDescriptor.class" in jar.namelist() and
                "de/vw/mib/asl/internal/carlife/common/NavigationHandler.class" in jar.namelist() and
                "de/vw/mib/bap/mqbab2/navsd/functions/CarLifeNav.class" in jar.namelist(),
                "Invalid PQ AAtoKombi navigation JAR")
    with ZipFile(BytesIO(helper_data)) as jar:
        require(jar.testzip() is None and set(jar.namelist()) == {"pq/aatokombi/Prepare.class", "gal.delta"},
                "Invalid AAtoKombi preparation JAR")
        require(jar.read("gal.delta")[:20] == sha1(plugin_data).digest(),
                "Mismatched AAtoKombi JAR and receiver")
        if jar.read("gal.delta")[20:24] == b"CLN1":
            for base in (DIRECTORY, "toolbox/gem/" + DIRECTORY):
                path = base + ESD
                require(b"activate_carlife.sh" in files[path + "mibstd2-nav.esd"] and
                        path + "scripts/activate_carlife.sh" in files and
                        b"akb_restore_carlife" in files[path + "scripts/deactivate_aatokombi.sh"],
                        "Native CarLife needs matching menus and recovery scripts. Use --local-menu before commit.")
    files["custom/java/AAtoKombi.jar"] = plugin_data
    files["custom/sal/PreparePQ.jar"] = helper_data


def add_local_climate(files, addon):
    # Only copy the payload. The standalone root script toggles installation.
    with ZipFile(addon) as archive:
        menu = files[DIRECTORY + ESD + "scripts/util_climate.sh"]
        require(archive.read("toolbox.sh") == menu.replace(b'action="$1"', b'action="toggle"'),
                "Rebuild the Climate SD package with the matching menu scripts")
        for name in ("Menu.jar", "pq.res", "zr.res", "merged.res", "frames.bin",
                     "Climate/climate.clm", "GenericCarAdjuster/Climate/0.gca",
                     "GenericCarAdjuster/Climate/1.gca"):
            path = "PQClimate/" + name
            files[path] = archive.read(path)
            require(files[path], f"Empty Climate resource: {path}")


def package(output, with_aatokombi=False, local_menu=False, climate=None):
    suffix = "-AAtoKombi" if with_aatokombi else ""
    if climate:
        suffix += "-Climate"
    artifact = output_path(output / f"MIBSTD2_Toolbox-PQ-P0478T{suffix}.zip")
    checksum = output_path(artifact.with_suffix(".zip.sha256"))
    source = subprocess.check_output(["git", "archive", "--format=tar", "HEAD", "--", *CONTENTS], cwd=ROOT)
    files = {}
    with tarfile.open(fileobj=BytesIO(source)) as tree:
        for entry in tree:
            if entry.isdir():
                continue
            require(entry.isfile(), f"Unsupported entry {entry.name}")
            files[entry.name] = tree.extractfile(entry).read()
    require(set(CONTENTS[3:]) <= files.keys(), "Missing Toolbox files")
    if local_menu:
        # Explicit local builds only. Never glob the working tree or include dumps,
        # OEM files, other local payloads or a developer's root toolbox.sh.
        for base in (DIRECTORY, "toolbox/gem/" + DIRECTORY):
            for name in (*CLIMATE_SCRIPTS, "mibstd2-nav.esd", "scripts/activate_carlife.sh",
                         "scripts/activate_aatokombi.sh", "scripts/deactivate_aatokombi.sh",
                         "scripts/util_aatokombi.sh", "scripts/export_carlife_log.sh",
                         "mibstd2-hmipatches.esd", "scripts/status_offroad.sh", "scripts/util_offroad.sh"):
                key = base + ESD + name
                files[key] = (ROOT / key).read_bytes()
            files[base + "hashes.txt"] = (ROOT / base / "hashes.txt").read_bytes()
        for key in ("tools/climate/SD.md", "tools/aatokombi/README.md", "tools/offroad/PQ-Offroad-P0478T.zip",
                    "tools/offroad/README.md"):
            files[key] = (ROOT / key).read_bytes()
    check(files)
    if with_aatokombi:
        add_local_aatokombi(files)
    if climate:
        add_local_climate(files, climate)
    output.mkdir(parents=True, exist_ok=True)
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
    checksum.write_text(line + "\n")
    print(line)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "dist")
    parser.add_argument("--with-aatokombi", action="store_true", help="Include the locally built CN PQ pair")
    parser.add_argument("--local-menu", action="store_true", help="Use local navigation, Climate and Offroad menus")
    parser.add_argument("--with-climate", type=Path, help="Include resources from a local PQ-Climate-SD.zip")
    args = parser.parse_args()
    package(args.output, args.with_aatokombi, args.local_menu, args.with_climate)
