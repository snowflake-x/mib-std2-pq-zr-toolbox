#!/bin/ksh
. /tsd/etc/persistence/esd/scripts/util_checksd.sh

LOG=/dev/shmem/carlife-nav.log
DIR="$VOLUME/dump/carlife"
STAMP=$(date +%Y%m%d%H%M%S) || exit 1
OUT="$DIR/$STAMP.log"

if [ ! -s "$LOG" ]; then
    echo "No CarLife log in RAM. Check Enable AAtoKombi and reboot before testing."
    echo "Export after navigating, before the next reboot."
    exit 1
fi

if ! mkdir -p "$DIR" || ! cp "$LOG" "$OUT" || [ ! -s "$OUT" ]; then
    echo "ERROR: Cannot save the log. Check the Toolbox drive."
    exit 1
fi
sync
echo "Saved CarLife navigation log to dump/carlife/$STAMP.log"
