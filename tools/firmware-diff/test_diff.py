"""No firmware or real device paths needed. Also test the original GEM source-and-wait wrapper."""
from hashlib import sha1
from io import BytesIO
import csv
import subprocess
import tarfile

TRAIN = "MST2_CN_VW_PQ_P0478T"


def fixture(sd, files):
    stock = sd / "stock"
    folder = stock / "cpu/base/20/default"
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / "cpu_base.tar.gz"
    with tarfile.open(archive, "w:gz", format=tarfile.USTAR_FORMAT) as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, BytesIO(data))
        link = tarfile.TarInfo("usr/lib/test.so")
        link.type, link.linkname = tarfile.SYMTYPE, "test.so.1"
        tar.addfile(link)
    data = archive.read_bytes()
    lines = ["[common]", f'Release = "{TRAIN}"', 'Variant = "17222"',
             r"[cpu\base\20\default\Application]", 'CheckSumSize = "83"',
             f'FileSize = "{len(data)}"', f'FileName = "{archive.name}"',
             'Destination = "/"', 'Variant = "17222"']
    for i, start in enumerate(range(0, len(data), 83)):
        lines.append(f'Checksum{i or ""} = "{sha1(data[start:start+83]).hexdigest()}"')
    lines.append("[Signature]")
    (stock / "metainfo2.txt").write_bytes("\r\n".join(lines).encode())
    return archive


def check(tmp, java, payload, launcher):
    sd, unit = tmp / "mp000", tmp / "unit"
    helper = sd / "toolbox/utils/FirmwareDiff.jar"
    helper.parent.mkdir(parents=True)
    helper.write_bytes(payload)
    files = {
        "tsd/tmp/hmi/HMI/jar/GEM.jar": b"stock",
        "tsd/tmp/hmi/runHMI.sh": b"start",
        "tsd/tmp/j9/bin/j9": b"vm",
        "bin/gzip": b"zip",
        "usr/lib/test.so.1": bytes(range(256)) * 260,
        "tsd/bin/media/media": b"binary",
        "tsd/etc/unrelated": b"ignore",
        "tsd/lib/" + "x"*64 + "/" + "lib"*16 + ".so": b"prefix",
    }
    archive = fixture(sd, files)
    for name, content in files.items():
        path = unit / name.replace("tsd/tmp/hmi/", "tsd/hmi/").replace("tsd/tmp/j9/", "j9/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    (unit / "usr/lib/test.so").symlink_to("test.so.1")
    vault = unit / "vault"
    vault.write_text(f"46924065 401 25 {TRAIN}\n")
    # Swap only the device-specific paths and the J9 invocation for the host test.
    script = launcher.decode().replace("/media/mp00", f"{tmp}/mp00")
    script = script.replace("/tsd/var/persistence/.persistence.vault", str(vault))
    script = script.replace("[ -x /j9/bin/j9 ]", f'[ -x "{java}" ]')
    script = script.replace("on -p 8 /j9/bin/j9 -jcl:foun11", f'"{java}" -Xverify:all')
    script = script.replace("-Djava.home=/j9", "").replace('"$sd/stock" / ', f'"$sd/stock" "{unit}" ')
    script = script.replace("date +%Y%m%d%H%M%S", "echo 20261217000102").replace("    sync\n", "    :\n")
    assert "on -p" not in script and '"$sd/stock" / ' not in script
    (sd / "toolbox.sh").write_text(script)
    base = sd / "dump/firmware-diff"

    def run(expected, *, sourced=False):
        cmd = ["ksh", sd / "toolbox.sh"]
        if sourced:
            cmd = ["ksh", "-c", 'i="$1"; . "$i/toolbox.sh" & wait $!', "gem", sd]
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=20)
        assert expected in proc.stdout, (proc.stdout, proc.stderr)
        assert ("FAILED" in proc.stdout) == (expected not in ["DONE", "PARTIAL"]), proc.stdout

    run("DONE", sourced=True)
    first = base / "20261217000102-1"
    assert "Same=7  Modified=0" in (first / "summary.txt").read_text()
    (unit / "tsd/hmi/HMI/jar/GEM.jar").write_bytes(b"STOCK")
    (unit / "usr/lib/test.so.1").write_bytes(b"different")
    (unit / "tsd/bin/media/media").unlink()
    (unit / "tsd/hmi/.pq-offroad").mkdir()
    (unit / "tsd/hmi/.pq-offroad/test.jar").write_bytes(b"addon")
    (unit / "tsd/lib/new.so").write_bytes(b"driver")
    run("DONE")
    second = base / "20261217000102-2"
    with (second / "files.tsv").open() as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    assert {r["path"]: r["status"] for r in rows if r["status"] != "SAME"} == {
        "/tsd/hmi/HMI/jar/GEM.jar": "MODIFIED", "/usr/lib/test.so.1": "MODIFIED",
        "/tsd/bin/media/media": "MISSING", "/tsd/hmi/.pq-offroad/test.jar": "ADDED",
        "/tsd/lib/new.so": "ADDED",
    }
    assert "Same=7" in (first / "summary.txt").read_text()
    assert (unit / "tsd/hmi/HMI/jar/GEM.jar").read_bytes() == b"STOCK"
    (unit / "tsd/bin/media/media").symlink_to(unit / "vault")
    run("PARTIAL")
    assert "LINK\tBIN" in (base / "20261217000102-3/changes.txt").read_text()
    vault.write_text("46924065 401 25 MST2_WRONG\n")
    run("Train mismatch")
    vault.write_text(f"46924065 401 25 {TRAIN}\n")
    meta = sd / "stock/metainfo2.txt"
    meta.write_bytes(meta.read_bytes().replace(b'Checksum1 = "', b'Checksum1 = "bad'))
    run("checksum mismatch")
    archive.unlink()
    run("Missing archive")
    fixture(sd, {**files, "tsd/bin/../bad": b"unsafe"})
    run("Invalid relative path")
    assert len(list(base.glob("*/summary.txt"))) == 3
    (tmp / "mp001/stock").mkdir(parents=True)
    (tmp / "mp001/stock/metainfo2.txt").touch()
    run("Two stock packages")
    print("PASS  clean, modified, added, missing, link, train, corruption, traversal, dual SD and repeated runs")
