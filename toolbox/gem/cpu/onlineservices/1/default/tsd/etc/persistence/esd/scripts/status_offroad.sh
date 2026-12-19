#!/bin/ksh
# Read-only GEM action. Never invoke the standalone toggle or change a marker.
LC_ALL=C
export LC_ALL
localdir=/tsd/hmi/.pq-offroad
flag=/tsd/var/pq-offroad

report() {
    echo "Status: $*"
    exit 0
}

[ -d "$localdir" ] || report "IDLE - logger not enabled."
[ -s "$localdir/session" ] || report "UNKNOWN - missing session."
read session < "$localdir/session" || report "UNKNOWN - cannot read session."
case "$session" in ''|*[!0-9]*) report "UNKNOWN - bad session." ;; esac

out=""
for slot in /media/mp000 /media/mp001; do
    dir="$slot/dump/offroad/$session"
    [ -f "$dir/ARMED" ] && read id < "$dir/ARMED" && [ "$id" = "$session" ] || continue
    [ -z "$out" ] || report "DUPLICATE - two SD cards match."
    out=$dir
done
[ -n "$out" ] || report "SD MISSING - check the original card."

# RUNNING survives both normal completion and an interrupted boot.
check_state() {
    [ -f "$out/ARMED" ] || report "SD MISSING - check the original card."
    if [ -f "$out/FAILED" ] || [ -f "$out/DONE" ]; then
        result=DONE
        [ ! -f "$out/FAILED" ] || result=FAILED
        echo "Status: $result"
        cat "$out/$result"
        echo "Use Disable Offroad Logger to restore."
        exit 0
    fi
    [ ! -f "$out/STOP" ] || report "STOP REQUESTED - check Disable."
    [ ! -f "$flag.armed" ] || report "ARMED - reboot with SD inserted."
    [ -f "$flag.used" ] || report "UNKNOWN - check boot markers."
    [ -f "$out/RUNNING" ] || report "NOT STARTED - allow 120s after boot."
}

# Use file growth, independent of GPS clock jumps. Model rows normally flush
# every second. With no services bound the recorder still logs every 10s.
size() {
    ls -l "$out/status.txt" "$out/model.csv" "$out/dynamic.csv" "$out/temperatures.csv" 2>/dev/null |
        awk '$5 ~ /^[0-9]+$/ { n++; total += $5 } END { if (n == 4) print int(total); else exit 1 }'
}

check_state
echo "Checking SD writes (up to 12s)..."
before=$(size) || report "STARTING - files not ready. Retry."
state="NO PROGRESS - retry or check SD."
seconds=0
while [ "$seconds" -lt 12 ]; do
    sleep 1
    check_state
    after=$(size) || report "UNKNOWN - cannot read log files."
    if [ "$after" -gt "$before" ]; then
        state=RECORDING
        break
    fi
    seconds=$((seconds + 1))
done
check_state
echo "Status: $state"

# Only read the ends of high-rate CSVs. Ignore incomplete rows during a flush.
# Counter snapshots are less frequent than live values. Keep zero distinct
# from missing/invalid data, and use the P0478T HMI's wheelAngle / 15 scale.
{
    tail -8 "$out/model.csv"
    echo
    tail -8 "$out/dynamic.csv"
} | awk -F, '
function number(v) { return v ~ /^-?[0-9]+([.][0-9]+)?([Ee][+-]?[0-9]+)?$/ }
function value(v, unit) { return number(v) ? v unit : "--" }
BEGIN { angle = power = pressure = oil = count = "--"; dsi = "no frames" }
/^[0-9]+ frames14=[0-9]+ valid14=[0-9]+ .* dropped=[0-9]+$/ {
    split($0, parts, " ")
    if (!seen) start = parts[1]
    seen = 1
    last = parts[1]
    count = substr(parts[3], 9)
    next
}
$1 ~ /^[0-9]+$/ && NF == 6 && $3 == "oil" {
    oil = "--"
    if ($2 == 1 && $4 == 1 && ($6 == "0" || $6 == "1"))
        oil = value($5, ($6 == "0" ? " C" : " F"))
}
$1 ~ /^[0-9]+$/ && (NF == 28 || NF == 33) {
    if ($1 > last) last = $1
    if (NF == 33) {
        frame = $1
        dsi = "invalid"
        angle = power = pressure = "--"
        if ($2 == 1) {
            dsi = "valid"
            if (number($3)) angle = int($3 / 15) " deg"
            power = value($12, " kW")
            pressure = value($14, " bar")
        }
    }
}
END {
    elapsed = int((last - start) / 1000)
    if (frame && last - frame > 10000) dsi = "old frame"
    print "Duration: " (seen && elapsed >= 0 && elapsed <= 930 ? elapsed " s" : "--") "   DSI14: " dsi
    print "Valid samples (10s stats): " count
    print "Steering: " angle "   Oil: " oil
    print "Power: " power "   Abs: " pressure
}' "$out/status.txt" "$out/temperatures.csv" -
