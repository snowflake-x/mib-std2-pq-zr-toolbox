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
    module, = (hmi.parents[1] / "etc/swdownload/modules").glob("hmi*.info")
    info = root / "etc/swdownload/modules" / module.name
    train = root / "var/persistence/.persistence.vault"
    for f in (launcher, config, info, train):
        f.parent.mkdir(parents=True, exist_ok=True)
    original = (hmi / "runHMI.sh").read_text()
    stock = (hmi / "HMI/config/bundles.properties").read_bytes()
    launcher.write_text(original)
    launcher.chmod(0o755)
    config.write_bytes(stock)
    info.write_bytes(module.read_bytes())
    local = root / "hmi/.pq-offroad"
    log = tmp / "mount.log"
    # No real mounts, sync calls, device paths, or invocation of the shipping J9.
    code = script.decode().replace("/tsd/", f"{root}/").replace("/media/mp00", f"{tmp}/mp00")
    code = code.replace("date +%Y%m%d%H%M%S", "echo 20261216123456")
    code = code.replace("mount -t qnx6 -o remount,", "echo ").replace("/dev/hd0t177 /", f">> {log}")
    code = re.sub(r"(?m)^(\s*)sync$", r"\1:", code)
    assert "/tsd/" not in code and "/dev/hd" not in code and "mount -t" not in code
    # The P0478T pdksh has print but no printf. Host ksh93 has both.
    code = "printf() { return 127; }\n" + code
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
        stock_line = next(line for line in generated.splitlines() if line.lstrip().startswith('VMOPTIONS="') and
                          "-Dbundles.properties=HMI/config/" in line)
        cmd = "\n".join(["VMOPTIONS=base", "BOOTCLASSPATH=original", "SYSTEM_RUNMODE=" + mode,
                         lines[0], stock_line, lines[1], lines[2], 'echo "$VMOPTIONS $BOOTCLASSPATH"'])
        return subprocess.check_output(["ksh", "-c", cmd], text=True).strip()

    train.write_text("46924065 401 25 WRONG\n")
    run("Unsupported train")
    assert not log.exists() and launcher.read_text() == original
    pq_train = "46924065 401 25 MST2_CN_VW_PQ_P0478T\n"
    train.write_text(pq_train)
    launcher.write_text(original.replace("VERSION=H29.319.93", "VERSION=H29.000.00"))
    run("Unsupported HMI version")
    launcher.write_text(original)
    for invalid in (stock + b"\nBundle.Name.77 = Used\n",
                    stock + b"\nBundle.Activator.77=another.Activator\n",
                    stock + b"\nBundle.Startup.Managed = 1, 77, 42\n",
                    stock.replace(b"23,15", b"77,15")):
        config.write_bytes(invalid)
        run("Bundle 77 in use")
        assert config.read_bytes() == invalid and not log.exists()
    for invalid in (stock + b"\nBundle.Startup.Autostart = 1,15\n",
                    stock.replace(b"23,15", b"23,15,17"),
                    stock.replace(b"StartupManager", b"OtherManager")):
        config.write_bytes(invalid)
        run("Expected one autostart")
        assert config.read_bytes() == invalid and not log.exists()
    config.write_bytes(stock)
    info.unlink()
    train.write_text("")
    run("Cannot identify P0478T")
    assert not log.exists() and launcher.read_text() == original

    pq = info.with_name("hmipq.info")
    zr = info.with_name("hmizr.info")
    mixed = original.replace("STD2NavPQ_CHN", "STD2Nav_CHN")
    mixed = mixed.replace('\nVMOPTIONS="$VMOPTIONS -Dbundles', '\n  VMOPTIONS="$VMOPTIONS -Dbundles')
    mixed = mixed.replace('\nPARAMETERS="$PARAMETERS -Xbootclasspath:',
                          '\nBOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$MIBJAR/AAtoKombi.jar"'
                          '\nPARAMETERS="$PARAMETERS -Xbootclasspath:')
    launcher.write_text(mixed)
    custom = re.sub(rb"(?m)^Bundle\.Startup\.Autostart = [^\n]+",
                    b"  Bundle.Startup.Autostart=1, 19, 10, 23, 15  ", stock)
    custom += b"\n# 77 is free\\nkeep literal escapes\\t\\c\nBundle.Name.177 = Other\n"
    config.write_bytes(custom)
    zr.write_text('Version = "4478046"\n')
    # Redirection can succeed while the command fails or writes a short file.
    # Neither failure may reach the system remount or leave an armed session.
    for body, message in (("return 1", "Cannot write environment.txt"),
                          ("echo truncated", "Cannot verify environment.txt")):
        (sd / "toolbox.sh").write_text("print() { " + body + "; }\n" + code)
        run(message)
        assert not log.exists() and launcher.read_text() == mixed and not local.exists()
        assert not list((sd / "dump/offroad").glob("*/ARMED"))
    # A failed private configuration write must clean up and remount read-only.
    short_config = 'print() { case "$3" in train=*) command print "$@" ;; *) echo truncated ;; esac; }\n'
    (sd / "toolbox.sh").write_text(short_config + code)
    run("Cannot verify bundles.properties")
    assert log.read_text().splitlines() == ["rw", "ro"]
    assert not local.exists() and launcher.read_text() == mixed and config.read_bytes() == custom
    assert not list((sd / "dump/offroad").glob("*/ARMED"))
    (sd / "toolbox.sh").write_text(code)
    print("PASS  no printf, failed and short SD writes, private config rollback")
    run("ARMED -")
    session = (local / "session").read_text().strip()
    env = (sd / "dump/offroad" / session / "environment.txt").read_text().splitlines()
    assert env[:5] == ["train=", "version=H29.319.93", "variant=STD2Nav_CHN", "hmipq=", "hmizr=4478046"]
    assert env[5] == ("isPQVariant_option=yes" if module.name == "hmipq.info" else "isPQVariant_option=no")
    private = (local / "bundles.properties").read_bytes()
    assert private.startswith(custom.replace(b"23, 15  ", b"23, 77,15  "))
    assert f"session={session} " in boot("normal")
    run("RESTORED")
    assert launcher.read_text() == mixed and config.read_bytes() == custom

    train.write_text(pq_train)
    pq.write_text('Version = "4478045"\n')
    run("ARMED -")
    session = (local / "session").read_text().strip()
    env = (sd / "dump/offroad" / session / "environment.txt").read_text()
    assert "train=MST2_CN_VW_PQ_P0478T" in env and "hmipq=4478045\nhmizr=4478046" in env
    run("RESTORED")
    zr.unlink()
    run("ARMED -")
    run("RESTORED")
    pq.unlink()
    unlabelled = mixed.replace("# HMI Variant: STD2Nav_CHN", "# customized")
    launcher.write_text(unlabelled)
    run("ARMED -")
    run("RESTORED")
    assert launcher.read_text() == unlabelled and config.read_bytes() == custom
    print("PASS  PQ/ZR metadata, mixed launcher, custom autostart, bundle collisions and diagnostics")

    info.write_bytes(module.read_bytes())
    launcher.write_text(original)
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
