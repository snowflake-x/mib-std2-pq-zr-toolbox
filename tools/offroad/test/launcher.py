"""Sandbox the sourced GEM script and only exercise generated boot fragments."""
import gzip
import re
import subprocess
from pathlib import Path


def test_launcher(tmp, hmi, script, payload, esd):
    root = tmp / "unit"
    sd = tmp / "mp000"
    sd.mkdir()
    (sd / "PQOffroad.jar.gz").write_bytes(payload)
    launcher = root / "hmi/runHMI.sh"
    config = root / "hmi/HMI/config/bundles.properties"
    info = root / "etc/swdownload/modules/hmipq.info"
    train = root / "var/persistence/.persistence.vault"
    for f in (launcher, config, info, train):
        f.parent.mkdir(parents=True, exist_ok=True)
    original = (hmi / "runHMI.sh").read_text()
    stock = (hmi / "HMI/config/bundles.properties").read_bytes()
    launcher.write_text(original)
    launcher.chmod(0o755)
    config.write_bytes(stock)
    info.write_bytes((hmi.parents[1] / "etc/swdownload/modules/hmipq.info").read_bytes())
    local = root / "hmi/.pq-offroad"
    log = tmp / "mount.log"
    # No real mounts, sync calls, device paths, or invocation of the shipping J9.
    code = script.decode().replace("/tsd/", f"{root}/").replace("/media/mp00", f"{tmp}/mp00")
    code = code.replace("date +%Y%m%d%H%M%S", "echo 20261216123456")
    code = code.replace("mount -t qnx6 -o remount,", "echo ").replace("/dev/hd0t177 /", f">> {log}")
    code = re.sub(r"(?m)^(\s*)sync$", r"\1:", code)
    assert "/tsd/" not in code and "/dev/hd" not in code and "mount -t" not in code
    (sd / "toolbox.sh").write_text(code)

    def run(expect, menu=None):
        cmd = ["ksh", "-c", 'i="$1"; . "$i/toolbox.sh" & wait $!', "probe", sd]
        if menu:
            cmd = ["ksh", scripts / (menu + "_offroad.sh")]
        result = subprocess.run(cmd, text=True, capture_output=True, timeout=12)
        assert expect in result.stdout, (result.stdout, result.stderr)
        if log.exists():
            entries = log.read_text().splitlines()
            assert entries == ["rw", "ro"] * (len(entries) // 2), entries

    def boot(mode):
        generated = launcher.read_text()
        lines = re.findall(r"(?ms)^# PQ-OFFROAD BEGIN\n(.*?)^# PQ-OFFROAD END\n", generated)
        assert len(lines) == 3
        stock_line = next(line for line in original.splitlines() if line.startswith('VMOPTIONS="') and
                          "-Dbundles.properties=" in line)
        cmd = "\n".join(["VMOPTIONS=base", "BOOTCLASSPATH=original", "SYSTEM_RUNMODE=" + mode,
                         lines[0], stock_line, lines[1], lines[2], 'echo "$VMOPTIONS $BOOTCLASSPATH"'])
        return subprocess.check_output(["ksh", "-c", cmd], text=True).strip()

    train.write_text("46924065 401 25 WRONG\n")
    run("Unsupported train")
    assert not log.exists() and launcher.read_text() == original
    train.write_text("46924065 401 25 MST2_CN_VW_PQ_P0478T\n")
    config.write_bytes(stock + b"\nBundle.Name.77 = Used\n")
    run("Existing hook")
    assert not log.exists()
    config.write_bytes(stock)
    (sd / "PQOffroad.jar.gz").write_bytes(payload[:-7])
    run("Bad payload")
    assert not local.exists() and launcher.read_text() == original
    (sd / "PQOffroad.jar.gz").write_bytes(payload)
    launcher.write_text(original.replace("-Xbootclasspath:", "-Xunsupported:"))
    run("Unsupported launcher")
    assert not local.exists()
    launcher.write_text(original)
    run("ARMED -")
    session = (local / "session").read_text().strip()
    assert (local / "PQOffroad.jar").read_bytes() == gzip.decompress(payload)
    assert (local / "original").read_text() == original
    assert (local / "bundles.properties").read_text().count(",77,15") == 1
    assert (local / "bundles.properties").read_text().endswith("Bundle.Activator.77 = pq.offroad.Activator\n")
    out = sd / "dump/offroad" / session
    assert (out / "runHMI.before").read_text() == original
    assert (out / "ARMED").is_file()
    default = "base -Dbundles.properties=HMI/config/bundles.properties original"
    assert boot("swdl") == default
    once = boot("normal")
    assert once == f"base -Dbundles.properties={local}/bundles.properties -Dpq.offroad.session={session} {local}/PQOffroad.jar:original", once
    assert boot("normal") == default
    (out / "RUNNING").touch()
    (out / "DONE").write_text("stop frames14=3\n")
    run("RESTORED")
    assert (out / "STOP").is_file() and launcher.read_text() == original
    assert not local.exists() and not list((root / "var").glob("pq-offroad.*"))
    assert launcher.stat().st_mode & 0o111 and config.read_bytes() == stock
    # Existing patches, later edits, and cancellation before reboot.
    mod = original.replace("\n# BOOTCLASSPATH=", '\nBOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:other.jar"\n# BOOTCLASSPATH=')
    launcher.write_text(mod)
    run("ARMED -")
    launcher.write_text(launcher.read_text() + "# unrelated\n")
    run("RESTORED")
    assert launcher.read_text() == mod + "# unrelated\n"
    assert not local.exists()
    launcher.write_text(original)
    launcher.chmod(0o644)
    run("ARMED -")
    (local / "PQOffroad.jar").unlink()
    assert boot("normal") == default
    run("Cancelled")
    assert launcher.read_text() == original and launcher.stat().st_mode & 0o777 == 0o644
    print("PASS  version gate, corrupt payload, boot once, SWDL, restore, preserve edits")

    scripts = root / "etc/persistence/esd/scripts"
    scripts.mkdir(parents=True)
    (scripts / "util_offroad.sh").write_text(code)
    for name in ["activate_offroad.sh", "deactivate_offroad.sh"]:
        entry = (esd / "scripts" / name).read_text()
        assert f"/tsd/etc/persistence/esd/scripts/{name}" in (esd / "mibstd2-hmipatches.esd").read_text()
        (scripts / name).write_text(entry.replace("/tsd/", f"{root}/"))
    run("not installed", "deactivate")
    run("Insert Toolbox SD", "activate")
    sd2 = tmp / "mp001"
    for slot in (sd, sd2):
        (slot / "custom/java").mkdir(parents=True)
        (slot / "custom/java/PQOffroad.jar.gz").write_bytes(payload)
    run("Keep only one", "activate")
    (sd / "custom/java/PQOffroad.jar.gz").unlink()
    run("ARMED -", "activate")
    session = (local / "session").read_text().strip()
    run("Already installed", "activate")
    assert (local / "session").read_text().strip() == session
    assert f"session={session} " in boot("normal") and boot("normal") == default
    run("RESTORED", "deactivate")
    assert (sd2 / "dump/offroad" / session / "STOP").is_file()
    run("not installed", "deactivate")
    run("ARMED -", "activate")
    sd2.rename(tmp / "removed")
    run("RESTORED", "deactivate")
    assert launcher.read_text() == original and not local.exists()
    print("PASS  GEM enable/disable, repeated action, SD2, missing and duplicate SD")
