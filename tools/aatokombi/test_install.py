"""Exercise the GEM scripts against a temporary unit, using the real preparation JAR."""
import subprocess

TRAIN = "MST2_CN_VW_PQ_P0478T"


def check(tmp, java, esd, plugin, helper, hmi, stock, patched, launcher, hybrid):
    unit, card = tmp / "tsd", tmp / "mp000"
    scripts = unit / "etc/persistence/esd/scripts"
    app = unit / "hmi/HMI/jar/AAtoKombi.jar"
    jxe = unit / "hmi/ifs/MIBHMI.jxe"
    boot = unit / "hmi/runHMI.sh"
    gal = unit / "lib/sal/gal/libext.google.gal.receiver.so"
    backup = gal.with_name(gal.name + ".aatokombi.bak")
    src = card / "custom/java/AAtoKombi.jar"
    prep = card / "custom/sal/PreparePQ.jar"
    mounts = tmp / "mounts"
    for d in (scripts, app.parent, jxe.parent, gal.parent, src.parent, prep.parent, card / "toolbox"):
        d.mkdir(parents=True)
    boot.write_text(launcher)
    jxe.write_bytes(hmi)
    gal.write_bytes(stock)
    for name in ("activate_aatokombi", "deactivate_aatokombi", "util_aatokombi", "util_checksd",
                 "util_backup", "check_reset", "export_carlife_log"):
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
        result = subprocess.run(["ksh", scripts / (action + "_aatokombi.sh"), train],
                                text=True, capture_output=True, timeout=30)
        assert (result.returncode == 0) == success, (result.stdout, result.stderr)
        assert not (tmp / "aatokombi-pq.so").exists()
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
    assert "AAtoKombi.jar" not in boot.read_text()
    assert mounts.read_text().splitlines() == ["rw", "ro"] * 3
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
