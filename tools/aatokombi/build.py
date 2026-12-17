"""Build the CN PQ pair locally or test the installer with synthetic inputs in CI."""
from argparse import ArgumentParser
from hashlib import sha1, sha256
from io import BytesIO
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from offroad.build import CPU, ESD, JAVA, ROOT, legacy, put, sync_files
from test_install import check

UPSTREAM = "1d36ae3171f11e0e8ad2f6572cbec94c212197c4"
GAL = "libext.google.gal.receiver.so"
PLUGIN = HERE / "AAtoKombi.jar"
HELPER = HERE / "PreparePQ.jar"
CLASS = "pq/aatokombi/Prepare.class"
PQ_HMI = bytes.fromhex("223b34b22e257eb327aeabf25ec9b5281369877b")
ZR_HMI = bytes.fromhex("691f3d0d7aa7d24ddcae7b746b532893132f535a")
GAL_SHA1 = bytes.fromhex("110e8f8ba14ba0342d8db431e0c498ce86af48cd")
INTERFACES = {
    "org/dsi/ifc/base/DSIBase", "org/dsi/ifc/androidauto2/Constants",
    "org/dsi/ifc/carlife/DSICarlife", "org/dsi/ifc/carlife/DSICarlifeListener",
    "de/vw/mib/asl/internal/carlife/CarlifeHSMTarget",
    "de/vw/mib/asl/internal/carlife/common/CarLifeGlobalProperties",
    "de/vw/mib/asl/internal/carlife/common/CarLifeModeHandling", "de/vw/mib/timer/TimerManager",
}


def main():
    parser = ArgumentParser()
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--source", type=Path, help="Local MrGame11/mib-std2-AAtoKombi checkout")
    parser.add_argument("--firmware", type=Path, help="Directory of local CN PQ P0478T inputs")
    parser.add_argument("--zr-hmi", type=Path, help="CN ZR P0478T factory MIBHMI.jxe for hybrid PQ units")
    args = parser.parse_args()
    if not args.ci and not (args.source and args.firmware and args.zr_hmi):
        parser.error("Local build requires --source, --firmware and --zr-hmi")
    if not __debug__:
        parser.error("Build requires assertions enabled")
    with TemporaryDirectory(prefix="aatokombi-") as folder:
        tmp = Path(folder)
        prepare = compile_helper(tmp, None if args.ci else args.firmware)
        if args.ci:
            test_fixture(tmp, prepare)
        else:
            prepare_source(tmp, args.source)
            build_local(tmp, prepare, args.firmware.resolve(), args.zr_hmi)
    print("PASS  CN PQ AAtoKombi installation, repeated enable, rollback and compatibility checks")


def compile_helper(tmp, firmware):
    flags = ["--release", "8"] if firmware is None else [
        "-source", "8", "-target", "8", "-bootclasspath", firmware / "classes.zip"]
    subprocess.run([JAVA / "javac", "-g:none", "-proc:none", "-Xlint:-options", *flags,
                    "-d", tmp, HERE / "Prepare.java"], check=True)
    return legacy((tmp / CLASS).read_bytes())


def build_local(tmp, prepare, firmware, zr_hmi):
    stock = (firmware / GAL).read_bytes()
    hmi = (firmware / "MIBHMI.jxe").read_bytes()
    zr = zr_hmi.read_bytes()
    assert sha1(stock).digest() == GAL_SHA1 and sha1(hmi).digest() == PQ_HMI, "Wrong PQ firmware"
    assert sha1(zr).digest() == ZR_HMI, "Wrong ZR reference"
    plugin, patched = build_plugin(tmp, firmware)
    check_cluster(tmp, plugin, firmware)
    # CN P0478T .rel.dyn has 10 initial RELATIVE entries. The upstream build inserts
    # its entries between those and the remaining 3712. Neither stock range ships.
    with ZipFile(BytesIO(plugin)) as mod, ZipFile(firmware / "MIBHMI.jar") as original:
        shadows = {name[:-6] for name in mod.namelist() if name in original.NameToInfo}
    assert len(shadows) == 19
    profiles = [class_profile(image, shadows | INTERFACES) for image in (hmi, zr)]
    helper = bundle(prepare, plugin, profiles, stock, patched, [(0x609c8, 80), (0x60a18, 29696)])
    verify_release(plugin, helper)
    check(tmp, JAVA / "java", ROOT / CPU / ESD, plugin, helper, hmi, stock, patched,
          (firmware / "runHMI.sh").read_text(), False)
    PLUGIN.write_bytes(plugin)
    HELPER.write_bytes(helper)
    (HERE / "LICENSE.md").write_bytes((tmp / "LICENSE.md").read_bytes().rstrip() + b"\n")
    files = [ESD / "mibstd2-nav.esd", ESD / "scripts/activate_aatokombi.sh",
             ESD / "scripts/util_aatokombi.sh", ESD / "scripts/export_carlife_log.sh"]
    sync_files({p: (ROOT / CPU / p).read_bytes() for p in files})
    print("Verified byte-for-byte against the local CN PQ build:", sha256(patched).hexdigest())


def prepare_source(tmp, source):
    archive = subprocess.check_output(["git", "-c", "core.autocrlf=false", "-C", source, "archive", "--format=tar",
                                       UPSTREAM, "jar", "shim", "tests", "LICENSE.md"])
    with tarfile.open(fileobj=BytesIO(archive)) as tree:
        tree.extractall(tmp, filter="data")
    subprocess.run(["git", "apply", "--unidiff-zero", HERE / "P0478T.patch"], cwd=tmp, check=True)
    for file in (HERE / "carlife").glob("*.java"):
        (tmp / "jar/src" / file.name).write_bytes(file.read_bytes())
    # The converted CN HMI has the real constants. The old upstream stub inlines zero.
    (tmp / "jar/src/org/dsi/ifc/androidauto2/Constants.java").unlink()


def build_plugin(tmp, firmware):
    (tmp / "jar/lib/MIBHMI.jar").symlink_to(firmware / "MIBHMI.jar")
    (tmp / "shim/lib" / GAL).symlink_to(firmware / GAL)
    for script in ("jar/build.sh", "shim/build.sh", "tests/jar/run.sh", "tests/shim/run.sh"):
        subprocess.run(["sh", script], cwd=tmp, check=True)
    (tmp / "foundation").mkdir()
    subprocess.run(["javac", "-source", "1.3", "-target", "1.3", "-encoding", "UTF-8", "-nowarn",
                    "-bootclasspath", firmware / "classes.zip", "-cp", firmware / "MIBHMI.jar",
                    "-d", tmp / "foundation", "@build/sources.txt"], cwd=tmp / "jar", check=True)
    result = BytesIO()
    with ZipFile(tmp / "jar/build/AAtoKombi.jar") as src, ZipFile(result, "w") as jar:
        for name in sorted(src.namelist()):
            if name.endswith(".class"):
                put(jar, name, src.read(name))
    return result.getvalue(), (tmp / "shim/build" / GAL).read_bytes()


def check_cluster(tmp, plugin, firmware):
    jar = tmp / "AAtoKombi.jar"
    jar.write_bytes(plugin)
    cp = f"{jar}:{firmware / 'MIBHMI.jar'}"
    subprocess.run([JAVA / "javac", "-proc:none", "-encoding", "UTF-8", "-classpath", cp,
                    "-d", tmp, HERE / "ClusterTest.java"], check=True)
    subprocess.run([JAVA / "java", "-ea", "-Xverify:all", "-cp", f"{cp}:{tmp}",
                    "de.vw.mib.bap.mqbab2.navsd.functions.ClusterTest", tmp / "carlife-nav.log"], check=True)


def class_profile(image, names):
    # J9 ROM directory entries contain two signed self-relative pointers, to
    # the UTF-8 class name and the class record. Only offsets and a digest ship.
    with ZipFile(BytesIO(image)) as jxe:
        entry = jxe.getinfo("rom.classes")
        assert entry.compress_type == 0
        start = entry.header_offset + 30 + sum(struct.unpack_from("<HH", image, entry.header_offset + 26))
    assert image[start:start + 4] == b"J99J"
    count, toc = struct.unpack_from("<I4xi", image, start + 12)
    directory = start + 20 + toc
    blocks = {}
    for pos in range(directory, directory + count * 8, 8):
        name_delta, class_delta = struct.unpack_from("<ii", image, pos)
        name_start = pos + name_delta
        length, = struct.unpack_from("<H", image, name_start)
        name = image[name_start + 2:name_start + 2 + length].decode("utf-8")
        if name in names:
            offset = pos + 4 + class_delta
            size, = struct.unpack_from("<I", image, offset)
            assert 0 < size and offset + size <= start + entry.file_size
            blocks[name] = (offset, size)
    assert blocks.keys() == names, names - blocks.keys()
    return profile(image, [(0, 4), (start, 8)] + sorted(blocks.values()))


def profile(image, blocks):
    ranges = b"".join(struct.pack(">II", offset, size) for offset, size in blocks)
    data = b"".join(image[offset:offset + size] for offset, size in blocks)
    return struct.pack(">H", len(blocks)) + ranges + sha1(data).digest()


def bundle(prepare, plugin, profiles, stock, patched, copies):
    base = bytearray(len(patched))
    base[:len(stock)] = stock
    header = sha1(plugin).digest() + b"".join(profiles) + struct.pack(">II", len(patched), len(stock))
    header += sha1(stock).digest()
    for start, size in copies:
        part = stock[start:start + size]
        dest = patched.index(part, len(stock))
        base[dest:dest + size] = part
        header += struct.pack(">III", start, dest, size)
    mask = bytes(a ^ b for a, b in zip(base, patched))
    result = BytesIO()
    with ZipFile(result, "w") as jar:
        put(jar, CLASS, prepare)
        put(jar, "gal.delta", header + mask + sha1(patched).digest())
    return result.getvalue()


def verify_release(plugin, helper):
    with ZipFile(BytesIO(plugin)) as jar:
        assert len(jar.namelist()) == 28 and jar.testzip() is None
        assert "de/vw/mib/asl/internal/carlife/common/NavigationHandler.class" in jar.namelist()
        assert "de/vw/mib/bap/mqbab2/navsd/functions/CarLifeNav.class" in jar.namelist()
        for name in jar.namelist():
            assert name.startswith("de/") and name.endswith(".class")
            assert jar.read(name)[:8] == bytes.fromhex("cafebabe0000002f"), name
    with ZipFile(BytesIO(helper)) as jar:
        delta = jar.read("gal.delta")
        assert sha256(delta).hexdigest() == "2eaca97ad5b209d7d382c3074e9fcb696453a2d6b5e9d3777b557b1227fc523e"
        assert delta[:20] == sha1(plugin).digest()


def test_fixture(tmp, prepare):
    # No OEM data in CI. Exercise the same Java reconstruction and both actual GEM scripts.
    stock = b"first table|second table|" + b"x" * 70000
    patched = b"changed" + stock[7:] + b"first table|new entries|second table|"
    plugin = b"synthetic plugin for the installer's digest and copy checks"
    images = (b"PQ classes|original", b"ZR classes|original")
    helper = bundle(prepare, plugin, [profile(hmi, [(0, 2), (3, 7)]) for hmi in images],
                    stock, patched, [(0, 12), (12, 13)])
    for i, hmi in enumerate(images):
        check(tmp / str(i), JAVA / "java", ROOT / CPU / ESD, plugin, helper,
              hmi.replace(b"original", b"modified"), stock, patched,
              '#!/bin/ksh\nBOOTCLASSPATH="$IFSDIR/MIBHMI.jxe"\n', i == 1)


if __name__ == "__main__":
    main()
