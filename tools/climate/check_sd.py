"""Run the packaged script against temporary copies of PQ and ZR firmware files."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import build

ESD = Path("cpu/onlineservices/1/default/tsd/etc/persistence/esd")


def main():
    pq, zr, package = map(Path, sys.argv[1:])
    with ZipFile(package) as archive:
        integrated = "toolbox.sh" not in archive.namelist()
    for case in ("pq", "edited", "zr", "failure", "unknown", "legacy"):
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp), zr if case == "zr" else pq, package, case, integrated)
        print(case, "passed")


def exercise(root, hmi, package, case, integrated):
    sd = root / "mp000"
    with ZipFile(package) as z:
        assert z.testzip() is None
        for name in z.namelist():
            if name == "toolbox.sh" or name.startswith(("PQClimate/", ESD.as_posix() + "/scripts/")):
                z.extract(name, sd)
    if case == "pq":
        check_menu(root, sd, hmi)
    unit = root / "unit/hmi"
    skin = unit / "Resources/skin0"
    skin.mkdir(parents=True)
    (unit / "HMI/config").mkdir(parents=True)
    for name in ("runHMI.sh", "HMI/config/bundles.properties",
                 "Resources/skin0/images.mcf", "Resources/skin0/imageidmap.res"):
        shutil.copy(hmi / name, unit / name)
    vault = root / "unit/var/persistence/.persistence.vault"
    vault.parent.mkdir(parents=True)
    vault.write_text("46924065 401 25 MST2_CN_VW_PQ_P0478T\n")
    if case == "edited":
        records = build.decode_mcf((skin / "images.mcf").read_bytes())
        build.pixels(records[505]).save(root / "img_504.png")
        build.replace_images(records, root)
        (skin / "images.mcf").write_bytes(build.encode_mcf(records))
    if case == "unknown":
        (skin / "imageidmap.res").write_bytes(b"unknown")
    original = snapshot(unit)
    scripts = sd / ESD / "scripts"
    entry = scripts / "util_climate.sh" if integrated else sd / "toolbox.sh"
    script = entry.read_text().replace("/tsd/", "./unit/").replace("/media/mp00", "./mp00")
    script = re.sub(r"mount -t qnx6 -o remount,(\w+) /dev/hd0t177 /", r"echo \1 >> mounts", script)
    script = re.sub(r"(?m)^ +sync$", "        :", script)
    script = re.sub(r"on -p 8 /j9/bin/j9 .*? -cp ", "java -Xverify:all -Xmx12m -cp ", script, flags=re.S)
    if case == "failure":
        # Interrupt installation after replacing the MCF, leaving restore intact.
        prefix, move, suffix = script.rpartition('mv -f "$localdir/newmap" "$skin/imageidmap.res"')
        assert move and "install_skin()" in prefix
        script = prefix + "false" + suffix
    assert "/dev/hd" not in script and "/tsd/" not in script and "mount -t" not in script
    (root / "installer.sh").write_bytes(script.encode())
    shell = shutil.which("ksh") or shutil.which("sh")
    if not shell:
        shell = Path(shutil.which("git")).parents[1] / "bin/sh.exe"

    def run(expected, action="install"):
        if integrated:
            wrapper = (scripts / f"{action}_climate.sh").read_text()
            command = wrapper.replace("ksh /tsd/etc/persistence/esd/scripts/util_climate.sh", "sh ./installer.sh")
            assert "/tsd/" not in command
        else:
            command = 'i=./mp000; . ./installer.sh & wait $!'
        result = subprocess.run([shell, "-c", command],
                                cwd=root, text=True, capture_output=True, timeout=45)
        assert expected in result.stdout, (result.stdout, result.stderr)
        if expected in ("FAILED", "Rolling back"):
            assert result.returncode != 0
        else:
            assert result.returncode == 0, result.stderr

    if integrated and case == "pq":
        run("NOT INSTALLED", "status")
        run("NOT INSTALLED", "uninstall")
        (sd / "PQClimate").rename(sd / "offline")
        run("FAILED")
        (sd / "offline").rename(sd / "PQClimate")
        assert not (root / "mounts").exists()
        assert not (sd / "backup").exists()
        assert snapshot(unit) == original
    if case == "unknown":
        run("FAILED")
        assert not (root / "mounts").exists()
    elif case == "failure":
        run("Rolling back")
    else:
        run("INSTALLED")
        backup, = (sd / "backup/PQClimate").iterdir()
        local = unit / ".pq-climate"
        assert (local / "recovery").read_bytes() == (backup / "recovery").read_bytes()
        assert (local / "recovery").stat().st_size < 128
        assert not (local / "next").exists()
        assert not (backup / "merged.mcf").exists()
        for name, data in original.items():
            if name == "runHMI.sh" or (case != "zr" and name.startswith("Resources/")):
                assert (backup / Path(name).name).read_bytes() == data
                assert not (local / Path(name).name).exists()
        subprocess.run([shell, "-n", unit / "runHMI.sh"], check=True)
        check_boot(shell, root, unit)
        assert b"PQ-CLIMATE" in (unit / "runHMI.sh").read_bytes()
        assert b",78,15" in (unit / ".pq-climate/bundles.properties").read_bytes()
        if case != "zr":
            merged = build.decode_mcf((skin / "images.mcf").read_bytes())
            assert len(merged) == 549
            assert merged[:517] == build.decode_mcf(original["Resources/skin0/images.mcf"])
            paths = build.decode_map((skin / "imageidmap.res").read_bytes())
            assert paths["0203010600/Climate/climate_bg.png"] == 549
            assert len(list(skin.rglob("*.clm"))) == 17
            assert len(list(skin.rglob("*.gca"))) == 34
        else:
            assert (skin / "images.mcf").read_bytes() == original["Resources/skin0/images.mcf"]
        installed = (skin / "images.mcf").read_bytes()
        if integrated:
            before = snapshot(unit)
            run("INSTALLED")
            (sd / "PQClimate").rename(sd / "offline")
            run("INSTALLED (zr)" if case == "zr" else "INSTALLED (pq)", "status")
            if case == "pq":
                jar = unit / ".pq-climate/Menu.jar"
                jar.rename(jar.with_suffix(".bak"))
                run("INCOMPLETE", "status")
                jar.with_suffix(".bak").rename(jar)
            assert snapshot(unit) == before
        if case == "legacy":
            (local / "recovery").unlink()
            for name in ("runHMI.sh", "images.mcf", "imageidmap.res", "next"):
                shutil.copy(backup / name, local / name)
            backup.rename(backup.parent / "old")
        elif case in ("pq", "zr"):
            before = snapshot(unit)
            hidden = root / "detached"
            backup.rename(hidden)
            run("FAILED", "uninstall")
            hidden.rename(backup)
            damaged = backup / ("runHMI.sh" if case == "zr" else "images.mcf")
            data = damaged.read_bytes()
            damaged.write_bytes(bytes([data[0] ^ 1]) + data[1:])
            run("FAILED", "uninstall")
            damaged.write_bytes(data)
            assert snapshot(unit) == before
            assert (root / "mounts").read_text().split() == ["rw", "ro"]
            assert not list(backup.parent.glob("removed-*"))
            if integrated:
                other = root / "mp001/backup/PQClimate" / backup.name
                other.parent.mkdir(parents=True)
                backup.rename(other)
                backup = other
        run("RESTORED", "uninstall")
        if integrated:
            run("NOT INSTALLED", "status")
            run("NOT INSTALLED", "uninstall")
        if case != "zr":
            removed, = backup.parent.glob("removed-*")
            assert (removed / "images.mcf").read_bytes() == installed
        if case != "legacy":
            assert (backup / "runHMI.sh").read_bytes() == original["runHMI.sh"]
        assert (root / "mounts").read_text().split() == ["rw", "ro", "rw", "ro"]
    assert snapshot(unit) == original
    assert not (unit / ".pq-climate").exists()


def check_boot(shell, root, unit):
    script = (unit / "runHMI.sh").read_text()
    start = script.index("# PQ-CLIMATE")
    end = script.index("\nfi", start) + 3
    hook = next(line for line in script.splitlines() if line.startswith('if [ "$pq_climate"'))
    for mode in ("normal", "swdl"):
        code = f'SYSTEM_RUNMODE={mode}\nBOOTCLASSPATH=original\n' + script[start:end] + "\n" + hook
        code += '\necho "$VMOPTIONS $BOOTCLASSPATH"'
        result = subprocess.check_output([shell, "-c", code], cwd=root, text=True)
        assert ("original:./unit/hmi/.pq-climate/Menu.jar" in result) == (mode == "normal")
        assert ("-Dbundles.properties=./unit/hmi/.pq-climate/bundles.properties" in result) == (mode == "normal")


def check_menu(root, sd, hmi):
    # Only substitute the two services supplied by the head unit. Run the shipped J9 bytecode.
    sources = {
        "ASLPropertyManager": """package de.vw.mib.asl;
            /** ASL notification surface used by the menu. */
            public interface ASLPropertyManager {
                /** Reports a runtime property update.
                 * @param id ASL property ID
                 * @param value new property value
                 */
                void valueChangedBoolean(int id, boolean value);
            }""",
        "ConfigurationManagerValueSetter": """package de.vw.mib.configuration;
            /** Runtime configuration surface used by the menu. */
            public interface ConfigurationManagerValueSetter {
                /** Sets a feature flag for the current session.
                 * @param key configuration name
                 * @param value requested state
                 */
                void setFeatureFlagValue(String key, boolean value);
            }""",
        "ServiceManager": """package de.vw.mib.asl.framework.internal.framework;
            import de.vw.mib.asl.ASLPropertyManager;
            import de.vw.mib.configuration.ConfigurationManagerValueSetter;
            /** Exposes the two service fields looked up by the shipped menu. */
            public class ServiceManager {
                /** Records ASL notifications in publication order. */
                public static ASLPropertyManager aslPropertyManager = (id, value) -> System.out.println(id + "=" + value);
                /** Records feature changes before the ASL notifications. */
                public static ConfigurationManagerValueSetter configManagerDiag = (key, value) -> System.out.println(key + "=" + value);
            }""",
        "Probe": """package pq.climate;
            /** Invokes the packaged publisher without waiting for HMI startup. */
            public class Probe {
                /** Publishes once against the test services.
                 * @param args unused
                 * @throws Exception if publication fails
                 */
                public static void main(String[] args) throws Exception { Menu.publish(); }
            }""",
    }
    files = []
    for name, source in sources.items():
        file = root / (name + ".java")
        file.write_text(source)
        files.append(file)
    cp = os.pathsep.join(map(str, (root, sd / "PQClimate/Menu.jar", hmi / "HMI/lib/osgi.jar")))
    subprocess.run(["javac", "-proc:none", "-cp", cp, "-d", root, *files], check=True)
    output = subprocess.check_output(["java", "-Xverify:all", "-cp", cp, "pq.climate.Probe"], text=True)
    assert output.splitlines()[:3] == ["ASL.Configuration.isSystem_climateMenuIconVisible=true",
                                       "1610080=true", "2110057=true"]


def snapshot(unit):
    return {p.relative_to(unit).as_posix(): p.read_bytes() for p in unit.rglob("*") if p.is_file()}


if __name__ == "__main__":
    main()
