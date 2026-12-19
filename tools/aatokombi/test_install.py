"""Exercise the GEM scripts against a temporary unit, using the real preparation JAR."""
import subprocess

TRAIN = "MST2_CN_VW_PQ_P0478T"


def check(tmp, java, esd, plugin, helper, hmi, stock, patched, launcher, hybrid, sal, native):
    unit, card = tmp / "tsd", tmp / "mp000"
    scripts = unit / "etc/persistence/esd/scripts"
    app = unit / "hmi/HMI/jar/AAtoKombi.jar"
    jxe = unit / "hmi/ifs/MIBHMI.jxe"
    boot = unit / "hmi/runHMI.sh"
    gal = unit / "lib/sal/gal/libext.google.gal.receiver.so"
    backup = gal.with_name(gal.name + ".aatokombi.bak")
    receiver = unit / "bin/sal/tsd.mibstd2.sal.main"
    original = receiver.with_name(receiver.name + ".aatokombi.bak")
    guard = receiver.with_name(receiver.name + ".aatokombi.jar")
    receiver.parent.mkdir(parents=True)
    receiver.write_bytes(sal)
    src = card / "custom/java/AAtoKombi.jar"
    prep = card / "custom/sal/PreparePQ.jar"
    mounts = tmp / "mounts"
    for d in (scripts, app.parent, jxe.parent, gal.parent, src.parent, prep.parent, card / "toolbox"):
        d.mkdir(parents=True)
    boot.write_text(launcher)
    jxe.write_bytes(hmi)
    gal.write_bytes(stock)
    for name in ("activate_aatokombi", "deactivate_aatokombi", "util_aatokombi", "util_checksd",
                 "util_backup", "check_reset", "export_carlife_log", "activate_carlife"):
        path = esd / "scripts" / (name + ".sh")
        code = path.read_text().replace("/tsd/", str(unit) + "/").replace("/media/mp00", str(tmp / "mp00"))
        code = code.replace("/dev/shmem/", str(tmp) + "/").replace(
            "on -p 8 /j9/bin/j9 -jcl:foun11", str(java) + " -Xverify:all").replace("-Djava.home=/j9", "")
        assert "mount -t" not in code and "/dev/hd" not in code
        (scripts / path.name).write_text(code)
    (scripts / "util_info.sh").write_text('TRAIN=$1\nSERIAL=test\n')
    (scripts / "util_mount.sh").write_text(f'echo rw >> {mounts}\n')
    (scripts / "util_mount_ro.sh").write_text(f'echo ro >> {mounts}\n')

    def run(action, success, train=TRAIN):
        name = "activate_carlife.sh" if action == "native" else action + "_aatokombi.sh"
        result = subprocess.run(["ksh", scripts / name, train],
                                text=True, capture_output=True, timeout=30)
        assert (result.returncode == 0) == success, (result.stdout, result.stderr)
        assert not (tmp / "aatokombi-pq.so").exists()
        assert not (tmp / "aatokombi-pq.sal").exists()
        return result.stdout + result.stderr

    assert "Missing on SD: custom/java/AAtoKombi.jar" in run("activate", False)
    src.write_bytes(plugin)
    assert "Missing custom/sal/PreparePQ.jar" in run("activate", False)
    prep.write_bytes(helper)
    assert "requires MST2_CN" in run("activate", False, "MST2_CN_VW_ZR_P0478T")
    other = prep.with_name("libkb_dm.so")
    other.touch()
    assert "Do not mix" in run("activate", False)
    other.unlink()
    src.write_bytes(b"wrong build")
    assert "AAtoKombi.jar does not match" in run("activate", False)
    src.write_bytes(plugin)
    gal.write_bytes(b"!" + stock[1:])
    assert "Original GAL does not match" in run("activate", False)
    gal.write_bytes(stock)
    jxe.write_bytes(bytes([hmi[0] ^ 1]) + hmi[1:])
    assert "HMI does not match" in run("activate", False)
    jxe.write_bytes(hmi)
    assert not mounts.exists() and not app.exists() and boot.read_text() == launcher
    for _ in range(2):
        output = run("activate", True)
        assert "Completed." in output
        assert ("ZR P0478T on PQ" if hybrid else "Matched HMI classes: PQ") in output
        assert jxe.read_bytes() == hmi
        assert app.read_bytes() == plugin and backup.read_bytes() == stock
        assert gal.read_bytes() == patched
        assert boot.read_text().count("-Xbootclasspath/p:$MIBJAR/AAtoKombi.jar") == 1
    assert "Completed." in run("deactivate", True)
    assert not app.exists() and not backup.exists() and gal.read_bytes() == stock
    assert jxe.read_bytes() == hmi
    assert boot.read_bytes() == launcher.encode()
    assert mounts.read_text().splitlines() == ["rw", "ro"] * 3
    assert receiver.read_bytes() == sal and not original.exists()
    receiver.write_bytes(b"?" + sal[1:])
    assert "Original SAL does not match" in run("native", False)
    assert mounts.read_text().splitlines() == ["rw", "ro"] * 3
    assert not app.exists() and not original.exists()
    receiver.write_bytes(sal)
    # Simulate an upgrade where the filesystem refuses the final executable swap.
    active = scripts / "activate_carlife.sh"
    real = active.read_text()
    current_boot = boot.read_bytes()
    app.write_bytes(b"previous plugin")
    active.write_text('mv() { case "$2" in *.sal.main.akbnew) return 1;; esac; command mv "$@"; }\n' + real)
    assert "Restoring the previous installation" in run("native", False)
    assert app.read_bytes() == b"previous plugin" and boot.read_bytes() == current_boot
    assert gal.read_bytes() == stock and receiver.read_bytes() == sal
    assert not original.exists() and not guard.exists()
    assert not list(unit.rglob("*.akbnew")) and not list(unit.rglob("*.akbprev"))
    active.write_text(real)
    for _ in range(2):
        assert "AA and native CarLife installed" in run("native", True)
        assert receiver.read_bytes() == native and original.read_bytes() == sal
        assert app.read_bytes() == plugin and guard.read_bytes() == helper
        assert backup.read_bytes() == stock and gal.read_bytes() == patched
        assert boot.read_text().count("-Xbootclasspath/p:$MIBJAR/AAtoKombi.jar") == 1
        assert boot.read_text().count("check_reset.sh") == 1
    assert "Disable AAtoKombi first" in run("activate", False)
    receiver.write_bytes(b"other firmware")
    assert "Unrecognized live SAL" in run("native", False)
    assert "Cannot verify or restore SAL" in run("deactivate", False)
    assert receiver.read_bytes() == b"other firmware" and original.read_bytes() == sal
    receiver.write_bytes(native)
    original.write_bytes(b"damaged backup")
    assert "Cannot verify or restore SAL" in run("deactivate", False)
    assert receiver.read_bytes() == native and app.exists()
    original.write_bytes(sal)
    prep.unlink()
    assert "Restored original CarLife SAL" in run("deactivate", True)
    assert receiver.read_bytes() == sal and not original.exists() and not guard.exists()
    assert not app.exists() and not backup.exists() and gal.read_bytes() == stock
    assert boot.read_bytes() == launcher.encode() and jxe.read_bytes() == hmi
    assert mounts.read_text().splitlines() == ["rw", "ro"] * 9
    # An unrelated later change must survive Disable along with the shared reset hook.
    prep.write_bytes(helper)
    assert "AA and native CarLife installed" in run("native", True)
    backup.unlink()
    assert "Missing original GAL" in run("deactivate", False)
    assert app.exists() and original.read_bytes() == sal and receiver.read_bytes() == native
    backup.write_bytes(stock)
    other_line = "# independent launcher change\n"
    boot.write_text(boot.read_text() + other_line)
    expected = "".join(line for line in boot.read_text().splitlines(True) if "AAtoKombi.jar" not in line)
    assert "Restored original CarLife SAL" in run("deactivate", True)
    assert boot.read_text() == expected and "check_reset.sh" in expected
    assert boot.with_name("runHMI.sh.bak").read_bytes() == launcher.encode()
    check_export(scripts / "export_carlife_log.sh", tmp / "carlife-nav.log", card)


def check_export(script, log, card):
    if not log.exists():
        log.write_text("1234 state connected=true owner=2\n")
    result = subprocess.run(["ksh", script], capture_output=True, text=True, check=True)
    saved, = (card / "dump/carlife").glob("*.log")
    assert saved.name in result.stdout and saved.read_bytes() == log.read_bytes()
    log.unlink()
    result = subprocess.run(["ksh", script], capture_output=True, text=True)
    assert result.returncode == 1 and "No CarLife log" in result.stdout
