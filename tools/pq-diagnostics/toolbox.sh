#!/bin/ksh
# custom_script.sh sources this file with i set to the drive it found.

pq_main() {
    if [ ! -f "$i/toolbox.sh" ]; then
        echo "Run from Toolbox > Tools > Run toolbox.sh"
        return 1
    fi
    report="$i/dump/pq-diagnostics-$(date +%Y%m%d-%H%M%S).txt"
    if mkdir -p "$i/dump" && pq_report > "$report"; then
        sync
        cat "$report"
        echo "Saved: $report"
    else
        echo "ERROR: Could not save $report"
        return 1
    fi
}

pq_report() {
    echo "PQ / 5F local snapshot - no ECU queries"
    date
    echo "Missing log entries do not mean missing vehicle signals."
    echo
    pq_settings /tsd/var/persistence/.persistence.vault
    echo
    echo "[WLAN interfaces]"
    ifconfig | awk '
        /^[^ \t]/ { iface = $1; sub(/:$/, "", iface) }
        iface ~ /^wlan[01]$/ {
            seen[iface] = 1
            if ($1 == "inet") ip[iface] = $2
        }
        END {
            for (n = 0; n < 2; n++) {
                k = "wlan" n
                print k, (n ? "AP" : "client"), (ip[k] ? ip[k] : (seen[k] ? "no IPv4" : "not listed"))
            }
        }'
    if [ -d /net/imx6 ]; then
        pq_log J5 on -f J5 sloginfo -t
    fi
    pq_log local sloginfo -t
}

pq_settings() {
    echo "[5F local settings - raw values]"
    if [ ! -r "$1" ]; then
        echo "Persistence vault unavailable"
        return
    fi
    # Only export the GEM keys for Sport HMI and the on-board computer.
    awk '
        $1 == 46924065 && $2 == 401 && $3 == 25 && match($4, /^MST2_[A-Za-z0-9_]+/) {
            print "Train:", substr($4, 1, RLENGTH)
        }
        $1 == 27263191 && $2 ~ /^(210|252|428|429)$/ && $4 ~ /^[0-9]+$/ { value[$2] = $4 }
        function show(id, label) { print label, id, "=", (id in value ? value[id] : "not found") }
        END {
            show(252, "Sport HMI menu")
            show(210, "BCMFA menu")
            show(428, "BCMFA BAP")
            show(429, "BCMFA bus")
        }' "$1"
}

pq_log() {
    echo
    echo "[$1 system log]"
    shift
    # Keep only known tokens. Raw logs may contain VIN, serial numbers and network keys.
    { "$@" || echo PQ_LOG_FAILED; } | awk '
        /^PQ_LOG_FAILED$/ { failed = 1; next }
        /STD_KEY_MU_VERSION:/ {
            sub(/^.*STD_KEY_MU_VERSION: */, "")
            if ($1 ~ /^[A-Z0-9]+$/ && length($1) >= 9 && length($1) <= 12) part = $1
            if ($3 ~ /^[0-9][0-9][0-9][0-9]/) mu = substr($3, 1, 4)
        }
        {
            line = toupper($0)
            if (match(line, /(^|[^A-Z0-9])7N0[ .-]*907[ .-]*530([ .-]*[A-Z][A-Z]?)?([^A-Z0-9]|$)/)) {
                id = substr(line, RSTART, RLENGTH)
                gsub(/[^A-Z0-9]/, "", id)
                sub(/(HW|SW)$/, "", id)
                candidates[id] = 1
                foundPart = 1
            }
            if (match($0, /WLAN is (available \(and detected via DSI\)|detected via DSI but not coded!|coded but not detected via DSI!|not available|coded and not yet detected via DSI)/) ||
                match($0, /Country not supported for WLAN|WLAN (is )?not allowed|WLAN is deactivated|Wifi chip became unavailable/)) {
                wlan[substr($0, RSTART, RLENGTH)]++
                foundWlan = 1
            }
            # P0478T spells coolant "cooleantTemp" in the board computer trace.
            if (match($0, /BC\.(oilTemp|cooleantTemp): *-?[0-9]+(\.[0-9]+)?, *unit *[01]/)) {
                reading = substr($0, RSTART, RLENGTH)
                temp[substr(reading, 1, index(reading, ":") - 1)] = reading
            }
        }
        /[Uu]pdateDynamicVehicleInfoHighFrequentViewOptions|ATTR_DYNAMICVEHICLEINFOHIGHFREQUENTVIEWOPTIONS/ { options++ }
        /[Uu]pdateDynamicVehicleInfoHighFrequent([^A-Za-z]|$)|ATTR_DYNAMICVEHICLEINFOHIGHFREQUENT([^A-Z]|$)/ { data++ }
        /[Uu]pdateBCOilTemperatureValue|ATTR_BCOILTEMPERATUREVALUE|BC\.oilTemp:/ { oil++ }
        /[Uu]pdateBCCoolantTemperature|ATTR_BCCOOLANTTEMPERATURE|BC\.cooleantTemp:/ { coolant++ }
        END {
            if (failed || !NR) { print "Log unavailable or empty"; exit }
            if (part) print "5F part:", part, "MU:", (mu ? mu : "unknown")
            print "19 gateway: not queried"
            for (id in candidates) print "Unverified gateway part number in log:", id
            if (!foundPart) print "No 7N0 907 530 candidate in log"
            for (msg in wlan) print "WLAN log:", msg, "x", wlan[msg]
            if (!foundWlan) print "No matching WLAN status in log"
            print "Matching log lines (not live readings):"
            print "HighFrequent options:", options+0, "data:", data+0
            print "Oil temperature:", oil+0, "coolant:", coolant+0
            for (key in temp) print "Last logged temperature:", temp[key]
        }'
}

pq_main
