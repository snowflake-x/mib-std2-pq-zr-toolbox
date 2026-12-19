#!/usr/bin/env python3
"""Build the standalone add-on and sync its menu integration for both GEM trees."""
import argparse
import csv
import gzip
from hashlib import sha1
from io import BytesIO
import os
from pathlib import Path
import struct
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.firmware_paths import FIRMWARE, ROOT, WORK

LAB = WORK / "hmi-lab"
MODULES = FIRMWARE / "MST2_CN_VW_PQ_P0478T_3G0919360JM/modules"
CPU = Path("cpu/onlineservices/1/default")
ESD = Path("tsd/etc/persistence/esd")
JAVA = Path(os.environ.get("JAVA_HOME") or subprocess.check_output(
    ["mise", "where", "java@zulu-21"], text=True).strip()) / "bin"


def legacy(data):
    # javac 21 has no 1.3 target. Use the actual Foundation boot API, plain
    # pre-generics Java, and reject modern constant pools before targeting J9.
    magic, minor, major, count = struct.unpack_from(">IHHH", data)
    assert (magic, minor, major) == (0xCAFEBABE, 0, 52)
    assert b"java/lang/StringBuilder" not in data
    pos, index = 10, 1
    while index < count:
        kind = data[pos]
        pos += 1
        if kind == 1:
            pos += 2 + struct.unpack_from(">H", data, pos)[0]
        elif kind in (3, 4, 9, 10, 11, 12):
            pos += 4
        elif kind in (5, 6):
            index += 1
            pos += 8
        elif kind in (7, 8):
            pos += 2
        else:
            raise ValueError(f"Unsupported J9 constant {kind}")
        index += 1
    return data[:6] + struct.pack(">H", 47) + data[8:]


def put(archive, name, data):
    info = ZipInfo(name)
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data, compress_type=ZIP_DEFLATED)


def test_recorder(tmp, cp):
    session = tmp / "drive"
    session.mkdir()
    (session / "ARMED").touch()
    subprocess.run([JAVA / "javac", "-proc:none", "-classpath", cp, "-d", tmp,
                    HERE / "test/Probe.java"], check=True)
    subprocess.run([JAVA / "java", "-ea", "-Xverify:all", "-cp", f"{tmp}:{cp}",
                    "pq.offroad.Probe", session], check=True, timeout=15)

    def rows(name):
        with (session / (name + ".csv")).open() as f:
            data = list(csv.DictReader(f))
        assert all(None not in row and None not in row.values() for row in data)
        return data

    zero, sample, invalid = rows("dynamic")
    assert len(sample) == 33 and zero["currentOutputPower"] == "0.0" and zero["vehicleSpeed"] == ""
    assert sample["wheelAngle"] == "-150" and sample["vehicleSpeed"] == "40.5"
    assert sample["currentOutputPower"] == "75.8" and sample["absChargingAirPressure"] == "1.25"
    assert sample["realVehicleSpeed"] == "" and sample["espWheelVelocityRearRight"] == "3.5"
    assert invalid["flag"] == "2"
    options = {r["field"]: r for r in rows("options")}
    assert len(options) == 34 and options["currentOutputPower"]["reason"] == "7"
    assert options["wheelAngle"]["state"] == "2" and options["vehicleSpeed"]["state"] == ""
    assert rows("limits")[0]["maxOutputPower"] == "0"
    oil, = rows("temperatures")
    assert oil["source"] == "oil" and oil["temperatureValue"] == "87.5"
    model = rows("model")[0]
    assert model["steeringAngle"] == "-10" and model["maxPower"] == "16054"
    summary = (session / "DONE").read_text()
    assert "null=2 dropped=0" in summary and "valid14=2" in summary
    assert "Wheel changed: yes" in summary and "Nonzero power/boost: 1/1" in summary
    assert "Nonzero max kW/boost: 0/0 of 1" in summary
    assert all("UNRELATED" not in f.read_text() for f in session.iterdir())
    print("PASS  DSI callbacks, null/zero/invalid, queue limit, model, STOP and release")


def sync_menu(script, payload):
    # Update only our records. Preserve existing file order, CRLF and signed metainfo.
    menu = ROOT / CPU / ESD
    files = {
        ESD / "mibstd2-hmipatches.esd": (menu / "mibstd2-hmipatches.esd").read_bytes(),
        ESD / "scripts/util_offroad.sh": script,
    }
    for action in ("activate", "status", "deactivate"):
        name = ESD / "scripts" / f"{action}_offroad.sh"
        files[name] = (ROOT / CPU / name).read_bytes()
    (ROOT / "custom/java/PQOffroad.jar.gz").write_bytes(payload)
    sync_files(files)


def sync_files(files):
    """Keep both GEM payloads and their CRLF manifests in sync."""
    main = ESD / "mibstd2-main.esd"
    version = (HERE / "VERSION").read_bytes().strip()[1:]
    files[main] = re.sub(rb'(?m)^(# Version:[ \t]+|[ \t]+label[ \t]+"Welcome to MIB STD2 PQ/ZR Toolbox v)[^"\s]+',
                         lambda match: match[1] + version, (ROOT / CPU / main).read_bytes())
    for base in (ROOT / CPU, ROOT / "toolbox/gem" / CPU):
        manifest = base / "hashes.txt"
        text = manifest.read_text()
        for path, data in files.items():
            target = base / path
            if not target.exists() or target.read_bytes() != data:
                target.write_bytes(data)
            first = f'FileName = "/{path.as_posix()}"'
            record = f'{first}\nFileSize = "{len(data)}"\nChecksum = "{sha1(data).hexdigest()}"'
            if first in text:
                text, count = re.subn(re.escape(first) + r'\nFileSize = "\d+"\nChecksum = "[a-f0-9]+"', record, text)
                assert count == 1
            else:
                text = text.rstrip("\n") + "\n\n" + record + "\n"
        manifest.write_bytes(text.replace("\n", "\r\n").encode("ascii"))


def build(tmp, ci):
    if ci:
        from test import fixtures
        cp = fixtures.api(tmp, JAVA / "javac")
        hmi = fixtures.launcher(tmp)
        compiler = ["--release", "8"]
    else:
        cp = f"{LAB}/MIBHMI.jar:{LAB}/platform.jar"
        foundation, = MODULES.glob("cpu_j9*/tsd/tmp/j9/lib/jclFoundation11/classes.zip")
        hmi, = MODULES.glob("cpu_hmipq*/tsd/tmp/hmi")
        compiler = ["-source", "8", "-target", "8", "-bootclasspath", foundation]
    classes = tmp / "classes"
    classes.mkdir()
    subprocess.run([JAVA / "javac", "-proc:none", "-g:none", "-Xlint:-options",
                    *compiler,
                    "-classpath", cp, "-d", classes, *sorted((HERE / "src").glob("*.java"))],
                   check=True)
    jar = tmp / "PQOffroad.jar"
    with ZipFile(jar, "w") as archive:
        for f in sorted((classes / "pq/offroad").glob("*.class")):
            put(archive, str(f.relative_to(classes)), legacy(f.read_bytes()))
    test_recorder(tmp, f"{jar}:{cp}")
    payload = gzip.compress(jar.read_bytes(), mtime=0)
    from test.launcher import test_launcher
    script = (HERE / "toolbox.sh").read_bytes()
    test_launcher(tmp, hmi, script, payload, ROOT / CPU / ESD)
    from test.status import test_status
    test_status(tmp, ROOT / CPU / ESD)
    if ci:
        # Never distribute the API doubles. Require byte-for-byte class parity
        # with the build made against the real J9 Foundation and HMI libraries.
        release = gzip.decompress((ROOT / "custom/java/PQOffroad.jar.gz").read_bytes())
        with ZipFile(jar) as result, ZipFile(BytesIO(release)) as approved:
            assert result.namelist() == approved.namelist()
            for name in result.namelist():
                if result.read(name) != approved.read(name):
                    raise ValueError(f"{name} differs from firmware build. Rebuild locally with build.py.")
        print("PASS  all CI classes identical to the firmware build")
        return
    sync_menu(script, payload)
    with ZipFile(HERE / "PQ-Offroad-P0478T.zip", "w") as archive:
        put(archive, "toolbox.sh", script)
        put(archive, "PQOffroad.jar.gz", payload)
    print("Built PQ-Offroad-P0478T.zip")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Build requires assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--ci", action="store_true", help="Verify using test doubles without firmware files")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="pq-offroad-") as directory:
        build(Path(directory), args.ci)
