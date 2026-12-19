#!/bin/ksh
# MIB STD2 Toolbox custom_script.sh sources this file with i set to the drive.
# Snapshot existing logs only. Never clear logs or enable diagnostic services.
(
    LC_ALL=C
    export LC_ALL
    case "$i" in
        /media/mp00[0-9]*) drive=$i ;;
        *) echo "ERROR: Run from Toolbox > Tools on the head unit."; exit 1 ;;
    esac
    [ -f "$drive/toolbox.sh" ] || exit 1
    base="$drive/dump/bt-media"
    mkdir -p "$base" || { echo "ERROR: Check SD write lock and space."; exit 1; }
    stamp=$(date +%Y%m%d-%H%M%S) || stamp=session
    n=1
    while [ -d "$base/$stamp-$n" ]; do n=$((n+1)); done
    out="$base/$stamp-$n"
    mkdir "$out" || { echo "ERROR: Cannot create session."; exit 1; }
    echo "Saving to $out"
    exec 2>>"$out/errors.txt"
    summary="$out/status.txt"
    echo "STARTED $stamp" >"$summary" || { echo "ERROR: SD write failed."; exit 1; }

    # Keep the producer exit code across the pipe without writing raw logs.
    snapshot() {
        name=$1
        shift
        file="$out/$name.log"
        {
            "$@"
            printf '\n__BTMEDIA_RC__ %s\n' "$?"
        } | awk '
            /^__BTMEDIA_RC__ / { rc=$2; seen=1; next }
            NF {
                total++
                s=tolower($0)
                if (s ~ /phonebook|pbap|vcard|contact|callhistory|password|token=|vin[ :=]|sms|[[:space:]]hfp/) next
                cover=(s ~ /cover[ _-]?art|album[ _-]?art|cover#|media#f#|range#|coverlink|coverdb|picserver|resourcelocator|thumbnail|imagehandle|unknown_cover/)
                pos=(s ~ /play(back)?(position|pos|time|status)|play_state|playstate|queryposition|playingtime|elapsedtime|seek|duration/)
                track=(s ~ /track|metadata|elementattributes|currententry|entryinfo|artist|album|songtitle|lyric|[.]lrc/)
                if (!cover && !pos && !track && s !~ /avrcp|a2dp|ar[qst][a-z]_av_|bttask|btmedia|bt_audio|bluetooth|wirelessadapter|ugzzf|obex|l2cap|mibstd2[.]media|dsimedia|player[.]|mediasource|std_key_mu_version|hw version = |, hardware=/) next
                gsub(/[[:xdigit:]][[:xdigit:]][:-][[:xdigit:]][[:xdigit:]][:-][[:xdigit:]][[:xdigit:]][:-][[:xdigit:]][[:xdigit:]][:-][[:xdigit:]][[:xdigit:]][:-][[:xdigit:]][[:xdigit:]]/, "[address]")
                print
                hits++; covers+=cover; positions+=pos; tracks+=track
            }
            END {
                printf "# rc=%s lines=%d matched=%d cover=%d position=%d track=%d\n", (seen ? rc : "missing"),total,hits,covers,positions,tracks
                if (!seen || rc != 0) exit 1
            }' >"$file" || return 1
        printf '%s ' "$name" >>"$summary" || return 1
        tail -1 "$file" >>"$summary" || return 1
    }

    nodes=J5
    [ -d /net/imx6 ] && nodes="iMX6 J5"
    failed=0
    for step in 0 1 2 3 4; do
        case $step in
            0) echo "Keep playing. Capturing recent history." ;;
            1) echo "BT: pause 3 seconds, then resume." ;;
            2) echo "BT: seek forward on phone if possible." ;;
            3) echo "BT: next track on phone." ;;
            4) echo "Final snapshot." ;;
        esac
        date >>"$summary" || { echo "ERROR: SD write failed."; exit 1; }
        for node in $nodes; do
            if [ "$nodes" != J5 ] && [ "$node" = J5 ]; then
                set -- on -f J5
            else
                set --
            fi
            if ! snapshot "$step-$node" "$@" sloginfo -t; then
                echo "WARNING: $step-$node failed. Retrying without -t."
                echo "$step-$node failed" >>"$summary"
                snapshot "$step-$node-retry" "$@" sloginfo || failed=1
            fi
            if [ "$step" = 0 ]; then
                { "$@" ps -Afl; printf '\n__PS_RC__ %s\n' "$?"; } |
                    awk '
                        /^__PS_RC__ / { ok=($2 == 0); next }
                        tolower($0) ~ /tsd[.]mibstd2[.](media|bluetooth|system[.]wirelessadapter|hmi)|[ \/]j9 / { print }
                        END { if (!ok) exit 1 }
                    ' >"$out/$node-processes.txt" || failed=1
            fi
        done
        if [ "$step" != 4 ]; then sleep 15 || exit 1; fi
    done
    result=DONE
    [ "$failed" = 0 ] || result=PARTIAL
    echo "$result" >>"$summary" && sync || { echo "ERROR: SD write failed."; exit 1; }
    echo "$result: $out"
    echo "Check status.txt for log counts and errors.txt for warnings."
)
