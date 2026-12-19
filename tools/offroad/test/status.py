"""Exercise the read-only GEM status action with the actual probe's CSV layout."""
import re
import subprocess


def test_status(tmp, esd):
    name = "status_offroad.sh"
    menu = (esd / "mibstd2-hmipatches.esd").read_text()
    assert re.search(r'/scripts/status_offroad.sh"\s+label\s+"Offroad Logger Status"', menu)
    assert menu.index("Enable Offroad Logger") < menu.index(name) < menu.index("Disable Offroad Logger")
    base = tmp / "query"
    local = base / "unit/hmi/.pq-offroad"
    flag = base / "unit/var/pq-offroad.armed"
    flag.parent.mkdir(parents=True)
    session = "202612171234561"
    out = base / "mp001/dump/offroad" / session
    other = base / "mp000/dump/offroad" / session
    for folder in (out, other):
        folder.mkdir(parents=True)
    code = (esd / "scripts" / name).read_text()
    code = code.replace("/tsd/", f"{base}/unit/").replace("/media/mp00", f"{base}/mp00")
    assert "/tsd/" not in code and "/media/" not in code
    script = base / name
    script.write_text(code)
    subprocess.run(["ksh", "-n", script], check=True)

    def snapshot():
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in base.rglob("*") if p.is_file()}

    def run(state, *lines, during=":"):
        # Simulate the logger at the first sleep. No head unit clock or devices.
        start = snapshot()
        cmd = 'sleep() { ' + during + '; }\n. "$1"'
        proc = subprocess.run(["ksh", "-c", cmd, "query", script, out], text=True,
                              capture_output=True, timeout=6)
        assert proc.returncode == 0 and not proc.stderr, (proc.stdout, proc.stderr)
        assert "Status: " + state in proc.stdout, proc.stdout
        for line in lines:
            assert line in proc.stdout, (line, proc.stdout)
        end = snapshot()
        changed = {p.name for p in start.keys() | end.keys() if start.get(p) != end.get(p)}
        assert changed == set(re.findall(r'/([\w.]+)"', during)), changed

    run("IDLE")
    local.mkdir(parents=True)
    (local / "session").write_text("../invalid\n")
    run("UNKNOWN")
    (local / "session").write_text(session + "\n")
    (other / "ARMED").write_text("9999\n")
    run("SD MISSING")
    (out / "ARMED").write_text(session + "\n")
    (other / "ARMED").write_text(session + "\n")
    run("DUPLICATE")
    (other / "ARMED").unlink()
    flag.write_text(session + "\n")
    run("ARMED")
    flag.rename(flag.with_suffix(".used"))
    run("NOT STARTED")
    (out / "RUNNING").touch()
    run("STARTING")
    for name in ("status.txt", "model.csv", "dynamic.csv", "temperatures.csv"):
        (out / name).write_bytes((tmp / "drive" / name).read_bytes())
    # Feed a known interval, one incomplete row, and the fixture's invalid final frame.
    stats = out / "status.txt"
    stats.write_text("100000 frames14=3 valid14=2 limits17=1 model=1 null=0 dropped=0\n")
    model = out / "model.csv"
    model.write_text("168000" + ",0" * 27 + "\n")
    run("NO PROGRESS", "DSI14: invalid", "Steering: --", "Power: --", "Abs: --", "Oil: 87.5 C")
    dynamic = out / "dynamic.csv"
    header, zero, sample, _ = dynamic.read_text().splitlines()
    tick = 'echo tick >> "$out/status.txt"'
    for row, angle, power, pressure in [(zero, 0, "0.0", "0.0"), (sample, -10, "75.8", "1.25")]:
        dynamic.write_text(header + "\n167900," + row.split(",", 1)[1] + "\n168001,1,9")
        run("RECORDING", "Duration: 68 s", "DSI14: valid", "Valid samples (10s stats): 2",
            f"Steering: {angle} deg", "Oil: 87.5 C", f"Power: {power} kW",
            f"Abs: {pressure} bar", during=tick)
    model.write_text("200000" + ",0" * 27 + "\n")
    run("RECORDING", "DSI14: old frame", during=tick)
    (out / "temperatures.csv").write_text("100001,1,oil,2,0,0\n")
    stats.write_text("100000 frames14=0 valid14=0 limits17=0 model=1 null=1 dropped=0\n")
    dynamic.write_text(header + "\n")
    run("RECORDING", "DSI14: no frames", "Valid samples (10s stats): 0", "Oil: --", "Power: --",
        during='echo 169000,1 >> "$out/model.csv"')
    run("STOP REQUESTED", during='echo stop > "$out/STOP"')
    (out / "STOP").unlink()
    run("DONE", "valid14=2", during='echo valid14=2 > "$out/DONE"')
    (out / "DONE").unlink()
    (out / "FAILED").write_text("java.io.IOException\n")
    run("FAILED", "java.io.IOException")
    other.rmdir()
    out.rename(other)
    run("FAILED")
    print("PASS  read-only GEM status, progress, stale logs, real CSVs, both SD slots and completion")
