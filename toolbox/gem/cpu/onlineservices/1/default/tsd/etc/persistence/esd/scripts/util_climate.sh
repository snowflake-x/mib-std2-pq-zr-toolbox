#!/bin/ksh
(
    LC_ALL=C
    export LC_ALL
    action="$1"
    hmi=/tsd/hmi
    skin=$hmi/Resources/skin0
    localdir=$hmi/.pq-climate
    record=$localdir/recovery
    launcher=$hmi/runHMI.sh
    bundles=$hmi/HMI/config/bundles.properties
    models="0200000000 0203010600 0203020400 0203020500 0203060100 0203060400 0203060500 0204010100 0204020800 0204060500 0204070400 0303030700 0404020800 0603030700 0607050000 0608010700 0608010702"
    layouts="Climate/climate.clm GenericCarAdjuster/Climate/0.gca GenericCarAdjuster/Climate/1.gca"

    fail() { echo "FAILED - $*"; exit 1; }
    same() {
        differences=$(cmp "$1" "$2" 2>&1) && [ -z "$differences" ]
    }
    copy() {
        cp "$1" "$2" && same "$1" "$2"
    }
    status() {
        if [ ! -d "$localdir" ]; then
            if grep -q '^# PQ-CLIMATE' "$launcher"; then
                echo "INCOMPLETE - launcher hook without backup."
            else
                echo "NOT INSTALLED"
            fi
            return
        fi
        [ -s "$localdir/Menu.jar" ] && [ -s "$localdir/bundles.properties" ] &&
            grep -q '^# PQ-CLIMATE' "$launcher" ||
            { echo "INCOMPLETE - check launcher and menu files."; return; }
        if [ -f "$record" ]; then
            read_record || { echo "INCOMPLETE - invalid recovery record."; return; }
            echo "SD backup: backup/PQClimate/$stamp"
        elif [ -s "$localdir/runHMI.sh" ] && same "$launcher" "$localdir/next"; then
            echo "Legacy installation - local backup."
        else
            echo "INCOMPLETE - missing recovery information."
            return
        fi
        if [ -f "$localdir/pq" ]; then
            for item in images.mcf imageidmap.res; do
                [ -s "$skin/$item" ] && { [ -f "$record" ] || [ -s "$localdir/$item" ]; } ||
                    { echo "INCOMPLETE - check $item."; return; }
            done
            for model in $models; do
                for part in $layouts; do
                    [ -s "$skin/Data/$model/$part" ] ||
                        { echo "INCOMPLETE - missing climate layout."; return; }
                done
            done
            echo "INSTALLED (pq) - menu and artwork present."
        else
            echo "INSTALLED (zr) - menu only."
        fi
    }
    read_record() {
        read stamp mode < "$record" || return 1
        case "$stamp" in ''|*[!0-9]*) return 1 ;; esac
        case "$mode" in
            pq) [ -f "$localdir/pq" ] ;;
            zr) [ ! -f "$localdir/pq" ] ;;
            *) return 1 ;;
        esac
    }
    recovery_record() {
        jar=$1
        echo "$stamp $mode"
        set -- "$work/runHMI.sh" "$work/next"
        if [ "$mode" = pq ]; then
            set -- "$@" "$work/imageidmap.res" "$work/images.mcf"
        fi
        export LD_LIBRARY_PATH=/j9/bin:/proc/boot:$LD_LIBRARY_PATH
        on -p 8 /j9/bin/j9 -jcl:foun11 -Xms2m -Xmx12m -Djava.home=/j9 \
            -Djava.io.tmpdir="$work" -cp "$jar" pq.climate.BackupCheck "$@"
    }
    find_backup() {
        read_record || fail "Invalid recovery record. Keep SD backups."
        expected=$(cat "$record") || fail "Cannot read recovery record."
        for slot in /media/mp000 /media/mp001; do
            work=$slot/backup/PQClimate/$stamp
            [ -d "$work" ] || continue
            actual=$(recovery_record "$localdir/Menu.jar") && [ "$actual" = "$expected" ] || continue
            sd=$slot
            return
        done
        fail "Missing or damaged SD backup: backup/PQClimate/$stamp"
    }
    select_card() {
        sd=
        for slot in /media/mp000 /media/mp001; do
            if [ "$action" = install ]; then
                [ -d "$slot/PQClimate" ] || continue
            else
                [ -d "$slot/backup/PQClimate" ] || [ -d "$slot/PQClimate" ] ||
                    [ -d "$slot/toolbox" ] || continue
            fi
            [ -z "$sd" ] || fail "Insert only one Toolbox or Climate SD card."
            sd=$slot
        done
        [ -n "$sd" ] || fail "Insert the Climate SD card (PQClimate at root)."
    }
    writable() {
        mount -t qnx6 -o remount,rw /dev/hd0t177 / || fail "Cannot mount RW."
        trap 'finish' 0
        trap 'exit 1' 1 2 15
    }
    finish() {
        if [ "$rollback" = yes ]; then
            echo "Rolling back."
            restore || echo "RESTORE INCOMPLETE - rerun from SD."
        fi
        sync
        mount -t qnx6 -o remount,ro /dev/hd0t177 / || echo "WARNING - remount RO failed."
    }
    restore() {
        if [ "$source" = sd ]; then
            # Stage on the HMI volume before replacement. A failed SD read must
            # leave the active files intact and the card available for retry.
            copy "$work/runHMI.sh" "$localdir/start" && chmod 755 "$localdir/start" || return 1
            if [ "$mode" = pq ]; then
                copy "$work/images.mcf" "$localdir/newmcf" &&
                copy "$work/imageidmap.res" "$localdir/newmap" &&
                mv -f "$localdir/newmcf" "$skin/images.mcf" &&
                mv -f "$localdir/newmap" "$skin/imageidmap.res" || return 1
            fi
            mv -f "$localdir/start" "$launcher" || return 1
        elif [ "$source" = legacy ]; then
            for item in runHMI.sh imageidmap.res images.mcf; do
                [ -f "$localdir/$item" ] || continue
                target=$skin/$item
                [ "$item" != runHMI.sh ] || target=$launcher
                mv -f "$localdir/$item" "$target" || return 1
            done
        fi
        if [ -f "$localdir/pq" ]; then
            for model in $models; do
                for part in $layouts; do
                    rm -f "$skin/Data/$model/$part" || return 1
                done
                base=$skin/Data/$model
                rmdir "$base/Climate" "$base/GenericCarAdjuster/Climate" "$base/GenericCarAdjuster" 2>/dev/null
            done
        fi
        rm -f "$record" "$localdir/pq" "$localdir/next" "$localdir/start" "$localdir/newmap" "$localdir/newmcf" \
            "$localdir/Menu.jar" "$localdir/bundles.properties" || return 1
        rmdir "$localdir"
    }
    prepare_menu() {
        awk '
        /^Bundle[.].*[.]78[ \t]*=/ || /^Bundle[.]Startup[.].*[,=][ \t]*78([, \t]|$)/ { exit 1 }
        /^Bundle[.]Startup[.]Autostart[ \t]*=/ {
            if (!sub(/,15[ \t]*$/, ",78,15")) exit 1
            lists++
        }
        {print}
        END {
            if (lists != 1) exit 1
            print "Bundle.Name.78 = PQClimate"
            print "Bundle.Activator.78 = pq.climate.Menu"
        }' "$bundles" > "$work/bundles.properties" || return 1
        awk -v dir="$localdir" '
        /^[ \t]*VMOPTIONS="\$VMOPTIONS -Dbundles.properties=HMI\/config\/bundles.properties"[ \t]*$/ {
            a++
            print "# PQ-CLIMATE"
            print "if [ \"$SYSTEM_RUNMODE\" = normal ] && [ -s " dir "/Menu.jar ] && [ -s " dir "/bundles.properties ]; then"
            print "    VMOPTIONS=\"$VMOPTIONS -Dbundles.properties=" dir "/bundles.properties\""
            print "    pq_climate=yes"
            print "else"
            print
            print "fi"
            next
        }
        /^[ \t]*PARAMETERS="\$PARAMETERS -Xbootclasspath:\$BOOTCLASSPATH"[ \t]*$/ {
            b++
            print "if [ \"$pq_climate\" = yes ]; then BOOTCLASSPATH=\"$BOOTCLASSPATH:" dir "/Menu.jar\"; fi"
        }
        {print}
        END { if (a != 1 || b != 1) exit 1 }' "$launcher" > "$work/next"
    }
    prepare_skin() {
        for model in $models; do
            for part in $layouts; do
                [ -s "$pkg/$part" ] && [ ! -e "$skin/Data/$model/$part" ] || return 1
            done
        done
        copy "$skin/images.mcf" "$work/images.mcf" &&
        copy "$skin/imageidmap.res" "$work/imageidmap.res" || return 1
        export LD_LIBRARY_PATH=/j9/bin:/proc/boot:$LD_LIBRARY_PATH
        on -p 8 /j9/bin/j9 -jcl:foun11 -Xms2m -Xmx12m -Djava.home=/j9 \
            -Djava.io.tmpdir="$work" -cp "$pkg/Menu.jar" pq.climate.Merge \
            "$work/images.mcf" "$pkg/frames.bin" "$work/merged.mcf" &&
            [ -s "$work/merged.mcf" ]
    }
    install_skin() {
        copy "$work/merged.mcf" "$localdir/newmcf" &&
        copy "$pkg/merged.res" "$localdir/newmap" &&
        touch "$localdir/pq" || return 1
        for model in $models; do
            for part in $layouts; do
                target=$skin/Data/$model/$part
                mkdir -p "${target%/*}" && copy "$pkg/$part" "$target" || return 1
            done
        done
        source=sd
        mv -f "$localdir/newmcf" "$skin/images.mcf" &&
        mv -f "$localdir/newmap" "$skin/imageidmap.res"
    }

    rollback=no
    source=staging
    case "$action" in
        status) status; exit 0 ;;
        install)
            [ ! -d "$localdir" ] || { status; exit 0; }
            select_card ;;
        uninstall)
            [ -d "$localdir" ] || { status; exit 0; } ;;
        toggle)
            # Only the standalone script inherits the selected SD slot from GEM Tools.
            case "$i" in /media/mp000|/media/mp001) sd=$i ;; *) fail "Use SD1 or SD2 in Toolbox Tools." ;; esac
            if [ -d "$localdir" ]; then action=uninstall; else action=install; fi ;;
        *) fail "Expected install, uninstall or status." ;;
    esac
    if [ "$action" = uninstall ]; then
        if [ -f "$record" ]; then
            find_backup
            source=sd
            same "$launcher" "$work/next" || same "$launcher" "$work/runHMI.sh" ||
                fail "Launcher changed. Remove later add-ons first."
        else
            # Earlier releases moved the originals into the HMI directory.
            source=legacy
            [ -s "$localdir/runHMI.sh" ] || fail "Missing recovery information."
            same "$launcher" "$localdir/next" || fail "Launcher changed. Remove later add-ons first."
            if [ -f "$localdir/pq" ]; then
                [ -s "$localdir/images.mcf" ] && [ -s "$localdir/imageidmap.res" ] ||
                    fail "Missing skin backup. Keep SD backups."
                select_card
            fi
        fi
        if [ -f "$localdir/pq" ] && [ -f "$skin/images.mcf" ]; then
            saved=$sd/backup/PQClimate/removed-$(date +%Y%m%d%H%M%S)
            mkdir -p "$sd/backup/PQClimate" && mkdir "$saved" &&
                copy "$skin/images.mcf" "$saved/images.mcf" &&
                copy "$skin/imageidmap.res" "$saved/imageidmap.res" ||
                fail "Cannot save current artwork. Check SD space."
        fi
        writable
        restore || fail "Restore incomplete. Retry before reboot."
        echo "RESTORED - restart the unit."
        exit 0
    fi
    pkg=$sd/PQClimate
    train=$(awk '/46924065 401 25/ {print $4; exit}' /tsd/var/persistence/.persistence.vault 2>/dev/null | sed 's/[^[:print:]]//g')
    case "$train" in
        MST2_CN_VW_PQ_P0478T) ;;
        '') grep -q 'Version = "4478045"' /tsd/etc/swdownload/modules/hmipq.info || fail "Unknown PQ train." ;;
        *) fail "Only CN VW PQ P0478T." ;;
    esac
    grep -q '^VERSION=H29[.]319[.]93$' "$launcher" || fail "Unexpected HMI."
    grep -q -e PQ-OFFROAD -e PQ-CLIMATE "$launcher" && fail "Check existing HMI hooks."
    [ -s "$pkg/Menu.jar" ] && [ -s "$skin/images.mcf" ] && [ -s "$pkg/merged.res" ] ||
        fail "Incomplete installation files."
    if same "$skin/imageidmap.res" "$pkg/pq.res"; then
        mode=pq
    elif same "$skin/imageidmap.res" "$pkg/zr.res"; then
        mode=zr
    else
        fail "Unknown image map. No changes."
    fi
    stamp=$(date +%Y%m%d%H%M%S) || fail "Cannot read clock."
    work=$sd/backup/PQClimate/$stamp
    mkdir -p "$sd/backup/PQClimate" && mkdir "$work" || fail "Check SD backup directory."
    copy "$launcher" "$work/runHMI.sh" && prepare_menu || fail "Unsupported launcher or bundles."
    if [ "$mode" = pq ]; then
        prepare_skin || fail "Skin preparation failed. No system changes."
    fi
    recovery_record "$pkg/Menu.jar" > "$work/recovery" || fail "Cannot verify SD backup."
    sync
    writable
    mkdir "$localdir" || fail "Cannot create add-on directory."
    rollback=yes
    copy "$pkg/Menu.jar" "$localdir/Menu.jar" &&
    copy "$work/bundles.properties" "$localdir/bundles.properties" &&
    copy "$work/recovery" "$record" &&
    copy "$work/next" "$localdir/start" && chmod 755 "$localdir/start" || fail "Menu staging failed."
    if [ "$mode" = pq ]; then
        install_skin || fail "Skin install failed."
    fi
    mv -f "$localdir/start" "$launcher" || fail "Launcher install failed."
    rollback=no
    if [ "$mode" = pq ]; then rm -f "$work/merged.mcf"; fi
    echo "INSTALLED ($mode) - restart the unit."
)
