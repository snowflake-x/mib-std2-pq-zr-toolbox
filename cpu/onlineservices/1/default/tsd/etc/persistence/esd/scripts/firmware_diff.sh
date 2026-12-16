#!/bin/ksh
# Also sourced as toolbox.sh by an unmodified Toolbox. Keep all settings local.
(
    LC_ALL=C
    export LC_ALL
    fail() {
        echo "FAILED - $*"
        exit 1
    }

    sd=
    for slot in /media/mp000 /media/mp001; do
        if [ -f "$slot/stock/metainfo2.txt" ]; then
            [ -z "$sd" ] || fail "Two stock packages. Keep only one SD inserted."
            sd=$slot
        fi
    done
    [ -n "$sd" ] && [ -d "$sd/stock/cpu" ] ||
        fail "Extract matching firmware to SD /stock (metainfo2.txt and cpu/)."
    helper="$sd/toolbox/utils/FirmwareDiff.jar"
    [ -s "$helper" ] || fail "Missing toolbox/utils/FirmwareDiff.jar on stock SD."
    [ -x /j9/bin/j9 ] || fail "J9 not found."
    train=$(awk '/46924065 401 25/ {print $4; exit}' /tsd/var/persistence/.persistence.vault 2>/dev/null | sed 's/[^[:print:]]//g')
    case "$train" in
        *[!A-Za-z0-9_.-]*) fail "Invalid unit train." ;;
        MST2_*) ;;
        *) fail "Could not read unit train." ;;
    esac

    base="$sd/dump/firmware-diff"
    stamp=$(date +%Y%m%d%H%M%S) || fail "Clock unavailable."
    case "$stamp" in ''|*[!0-9]*) fail "Invalid clock." ;; esac
    [ ! -L "$sd/dump" ] && [ ! -L "$base" ] && mkdir -p "$base" || fail "Check SD write lock."
    n=1
    while [ -e "$base/$stamp-$n" ]; do n=$((n + 1)); done
    out="$base/$stamp-$n"
    mkdir "$out" || fail "Cannot create report on SD."
    echo "Read-only check. Keep the SD inserted until finished."
    echo "Report in dump/firmware-diff/$stamp-$n"
    export LD_LIBRARY_PATH=/j9/bin:/proc/boot:${LD_LIBRARY_PATH}
    # Independent Foundation VM, no HMI class path, lifecycle hooks or firmware code.
    cd "$out" || fail "Cannot access report folder."
    on -p 8 /j9/bin/j9 -jcl:foun11 -Xms2m -Xmx12m -Djava.home=/j9 \
        -Djava.io.tmpdir="$out" -cp "$helper" pq.diff.FirmwareDiff \
        "$sd/stock" / "$train" "$out" 2>"$out/errors.txt"
    rc=$?
    if [ "$rc" -ne 0 ] || [ ! -s "$out/summary.txt" ]; then
        head -n 6 "$out/errors.txt"
        fail "Incomplete scan. Ignore partial files and check errors.txt."
    fi
    sync
    echo "See changes.txt and files.tsv on SD."
)
