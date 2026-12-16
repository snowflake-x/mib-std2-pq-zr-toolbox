#!/bin/ksh
# Shared by the two GEM actions and the standalone SD script. P0478T only.
(
    LC_ALL=C
    export LC_ALL
    hmi=/tsd/hmi/runHMI.sh
    bundles=/tsd/hmi/HMI/config/bundles.properties
    localdir=/tsd/hmi/.pq-offroad
    flag=/tsd/var/pq-offroad
    changed=no
    staged=no

    fail() {
        echo "ERROR - $*"
        exit 1
    }
    same() {
        differences=$(cmp "$1" "$2" 2>&1) && [ -z "$differences" ]
    }
    cleanup() {
        # Only files owned by this add-on. Never touch runHMI.sh.bak or reset hooks.
        rm -f "$flag.armed" "$flag.used" "$localdir/next" "$localdir/session" \
            "$localdir/original" "$localdir/check" "$localdir/PQOffroad.jar" \
            "$localdir/bundles.properties" || return 1
        rmdir "$localdir"
    }
    readonly_mount() {
        sync
        mount -t qnx6 -o remount,ro /dev/hd0t177 / || return 1
        changed=no
    }
    finish() {
        if [ "$changed" = yes ]; then
            if [ "$staged" = yes ] && ! grep -q '^# PQ-OFFROAD BEGIN' "$hmi"; then
                cleanup || echo "Check staging files before retry."
            fi
            readonly_mount || echo "WARNING - remount RO failed. Reboot before use."
        fi
    }
    writable_mount() {
        trap 'finish' 0
        trap 'exit 1' 1 2 15
        mount -t qnx6 -o remount,rw /dev/hd0t177 / || fail "Cannot remount system."
        changed=yes
    }
    unpatch() {
        sed '/^# PQ-OFFROAD BEGIN$/,/^# PQ-OFFROAD END$/d' "$1"
    }
    patch() {
        # Leave both stock lines intact, so removing the marked regions must
        # reproduce the input byte for byte. No code is loaded from the SD at boot.
        awk -v id="$session" -v dir="$localdir" -v flag="$flag" '
        $0 == "VMOPTIONS=\"$VMOPTIONS -Dbundles.properties=HMI/config/bundles.properties\"" {
            a++
            print "# PQ-OFFROAD BEGIN"
            print "pq_record=no"
            print "if [ \"$SYSTEM_RUNMODE\" = normal ] && [ -s " dir "/PQOffroad.jar ] &&"
            print "   [ -s " dir "/bundles.properties ] && [ -f " flag ".armed ] &&"
            print "   mv " flag ".armed " flag ".used; then"
            print "    pq_record=yes"
            print "    VMOPTIONS=\"$VMOPTIONS -Dbundles.properties=" dir "/bundles.properties -Dpq.offroad.session=" id "\""
            print "else"
            print "# PQ-OFFROAD END"
            print
            print "# PQ-OFFROAD BEGIN"
            print "fi"
            print "# PQ-OFFROAD END"
            next
        }
        $0 == "PARAMETERS=\"$PARAMETERS -Xbootclasspath:$BOOTCLASSPATH\"" {
            if (a != 1) exit 1
            b++
            print "# PQ-OFFROAD BEGIN"
            print "if [ \"$pq_record\" = yes ]; then"
            print "    BOOTCLASSPATH=\"" dir "/PQOffroad.jar:$BOOTCLASSPATH\""
            print "fi"
            print "# PQ-OFFROAD END"
        }
        { print }
        END { if (a != 1 || b != 1) exit 1 }' "$1"
    }

    [ -s "$hmi" ] || fail "Missing runHMI.sh."
    action=toggle
    case "$1" in
        enable|disable) action=$1 ;;
        *)
            case "$i" in
                /media/mp000|/media/mp001) sd=$i ;;
                *) fail "Use Toolbox > Tools on SD1 or SD2." ;;
            esac
            payload="$sd/PQOffroad.jar.gz"
            ;;
    esac
    if [ -d "$localdir" ]; then
        [ "$action" != enable ] || fail "Already installed. Use Disable Offroad Logger."
        [ -s "$localdir/session" ] || fail "Incomplete staging directory."
        read session < "$localdir/session" || fail "Unreadable local session."
        case "$session" in ''|*[!0-9]*) fail "Invalid session." ;; esac
        # Search both slots for the original session. Permit rollback even if
        # the SD is missing. Never create a directory on an unmounted path.
        out=""
        for slot in /media/mp000 /media/mp001; do
            if [ -f "$slot/dump/offroad/$session/ARMED" ]; then
                out="$slot/dump/offroad/$session"
                break
            fi
        done
        if [ -n "$out" ]; then
            echo "Stopping $session"
            echo stop > "$out/STOP" || fail "SD write failed. Keep card inserted."
            waitsec=0
            while [ -f "$out/RUNNING" ] && [ ! -f "$out/DONE" ] && [ ! -f "$out/FAILED" ] && [ "$waitsec" -lt 6 ]; do
                sleep 1
                waitsec=$((waitsec + 1))
            done
            if [ -f "$out/DONE" ]; then
                cat "$out/DONE"
            elif [ -f "$out/FAILED" ]; then
                echo "Capture failed"
                cat "$out/FAILED"
            elif [ -f "$flag.armed" ]; then
                echo "Cancelled - boot hook did not run."
            else
                echo "No completion confirmed. Reboot before eject."
            fi
        else
            echo "Session SD missing. Reboot before eject."
        fi
        writable_mount
        rm -f "$flag.armed" || fail "Cannot disarm."
        if grep -q '^# PQ-OFFROAD BEGIN' "$hmi"; then
            # Preserve unrelated changes. Check that applying our patch to the
            # reconstructed original would produce exactly the current launcher.
            cp -p "$hmi" "$localdir/next" &&
                unpatch "$hmi" > "$localdir/next" &&
                patch "$localdir/next" > "$localdir/check" &&
                same "$localdir/check" "$hmi" &&
                ksh -n "$localdir/next" 2>/dev/null ||
                fail "Launcher changed. Disarmed, did not overwrite."
            sync
            mv -f "$localdir/next" "$hmi" || fail "Cannot restore launcher."
        elif ! same "$hmi" "$localdir/original"; then
            fail "Unknown launcher. Disarmed, did not overwrite."
        fi
        cleanup || fail "Check local add-on files."
        readonly_mount || fail "Remount RO failed. Reboot."
        echo "RESTORED - reboot before removing SD."
        exit 0
    fi

    if [ "$action" = disable ]; then
        echo "Offroad Logger is not installed."
        exit 0
    fi
    if [ "$action" = enable ]; then
        sd=""
        for slot in /media/mp000 /media/mp001; do
            if [ -s "$slot/custom/java/PQOffroad.jar.gz" ]; then
                [ -z "$sd" ] || fail "Keep only one Offroad Logger SD inserted."
                sd=$slot
            fi
        done
        [ -n "$sd" ] || fail "Insert Toolbox SD with custom/java/PQOffroad.jar.gz."
        payload="$sd/custom/java/PQOffroad.jar.gz"
    fi
    base="$sd/dump/offroad"
    echo "Offroad logger - CN PQ P0478T only"
    [ -s "$payload" ] || fail "Missing PQOffroad.jar.gz."
    [ ! -e "$flag.armed" ] && [ ! -e "$flag.used" ] || fail "Stale session marker."
    train=$(awk '/46924065 401 25/ {print $4; exit}' /tsd/var/persistence/.persistence.vault 2>/dev/null | sed 's/[^[:print:]]//g')
    case "$train" in ''|MST2_CN_VW_PQ_P0478T) ;; *) fail "Unsupported train $train" ;; esac
    grep -q '^Version = "4478045"' /tsd/etc/swdownload/modules/hmipq.info &&
        grep -q '^VERSION=H29[.]319[.]93$' "$hmi" &&
        grep -q '^# HMI Variant: STD2NavPQ_CHN$' "$hmi" &&
        grep -q '^Bundle.Startup.Autostart = 1,10,76,19,11,16,18,44,12,13,14,72,17,23,15$' "$bundles" ||
        fail "HMI or bundle mismatch. No changes."
    if grep -q -e 'PQ-OFFROAD' -e 'pq_record' -e 'pq-offroad' "$hmi" || grep -q '77' "$bundles"; then
        fail "Existing hook or bundle 77. No changes."
    fi

    mkdir -p "$base" || fail "Check SD write lock."
    stamp=$(date +%Y%m%d%H%M%S) || fail "No clock."
    case "$stamp" in ''|*[!0-9]*) fail "Invalid clock." ;; esac
    n=1
    while [ -e "/media/mp000/dump/offroad/$stamp$n" ] || [ -e "/media/mp001/dump/offroad/$stamp$n" ]; do
        n=$((n + 1))
    done
    session="$stamp$n"
    out="$base/$session"
    mkdir "$out" && cp "$hmi" "$out/runHMI.before" && same "$hmi" "$out/runHMI.before" ||
        fail "Cannot verify SD backup. No changes."
    echo "Preparing $session - do not interrupt."
    writable_mount
    mkdir "$localdir" || fail "Cannot stage launcher."
    staged=yes
    echo "$session" > "$localdir/session" &&
        cp -p "$hmi" "$localdir/original" && same "$hmi" "$localdir/original" &&
        gzip -dc "$payload" > "$localdir/PQOffroad.jar" &&
        [ -s "$localdir/PQOffroad.jar" ] || fail "Bad payload or insufficient space."

    # Build a private copy from the current config. Keep the StartupManager last.
    awk '/^Bundle[.]Startup[.]Autostart = / { n++; sub(/,15$/, ",77,15") }
         {print}
         END {
             if (n != 1) exit 1
             print "Bundle.Name.77 = PQOffroad"
             print "Bundle.Activator.77 = pq.offroad.Activator"
         }' "$bundles" > "$localdir/bundles.properties" &&
        grep -q ',77,15$' "$localdir/bundles.properties" &&
        grep -q '^Bundle.Activator.77 = pq.offroad.Activator$' "$localdir/bundles.properties" &&
        chmod 755 "$localdir" && chmod 644 "$localdir/PQOffroad.jar" "$localdir/bundles.properties" ||
        fail "Cannot prepare bundle config."

    cp -p "$hmi" "$localdir/next" &&
        patch "$localdir/original" > "$localdir/next" &&
        ksh -n "$localdir/next" 2>/dev/null &&
        unpatch "$localdir/next" > "$localdir/check" &&
        same "$localdir/check" "$hmi" || fail "Unsupported launcher. No changes."
    echo "$session" > "$out/ARMED" && echo "$session" > "$flag.armed" ||
        fail "Cannot arm session."
    sync
    same "$hmi" "$localdir/original" && mv -f "$localdir/next" "$hmi" ||
        fail "Cannot activate."
    staged=no
    readonly_mount || fail "Remount RO failed. Reboot."
    echo "ARMED - keep SD inserted and reboot."
    if [ "$action" = enable ]; then
        echo "Use Disable Offroad Logger to stop + restore."
    else
        echo "Up to 15 min. Run again to stop + restore."
    fi
)
