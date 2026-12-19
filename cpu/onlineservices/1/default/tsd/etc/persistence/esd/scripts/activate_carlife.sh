#!/bin/ksh
# Opt-in CN P0478T installation. Reuse AA's compatibility checks and reset hook.
AKB_NATIVE=1

akb_copy() {
	cp "$1" "$2" && cmp "$1" "$2" && chmod "$3" "$2"
}

akb_backup_once() {
	[ ! -f "$2" ] || return 0
	akb_copy "$1" "$2.new" 755 && mv -f "$2.new" "$2"
}

akb_stage_native() {
	# Keep the live binaries untouched until all copies, backups and the HMI
	# launcher are ready. Never truncate an executable mapped by the running SAL.
	akb_copy "$AKB_PQ_SAL" "$AKB_SAL.akbnew" 755 &&
	akb_copy "$AKB_PQ_GAL" "$LIVE_GAL.akbnew" 755 &&
	akb_copy "$JAR_SRC" "$LIVE_JAR.akbnew" 644 &&
	akb_copy "$PQ_HELPER" "$AKB_GUARD.akbnew" 644 &&
	akb_copy "$LIVE_GAL" "$LIVE_GAL.akbprev" 755 &&
	akb_copy "$HMI_SH" "$HMI_SH.akbprev" 755 || return 1
	if [ -f "$LIVE_JAR" ]; then
		akb_copy "$LIVE_JAR" "$LIVE_JAR.akbprev" 644 || return 1
	fi
	akb_make_boot "$HMI_SH.akbnew" || return 1

	akb_backup_once "$LIVE_GAL" "$GAL_BU" &&
	akb_backup_once "$HMI_SH" "$BU" &&
	mv -f "$AKB_GUARD.akbnew" "$AKB_GUARD" &&
	akb_backup_once "$AKB_SAL" "$AKB_SAL_BU" || return 1
	sync
}

akb_commit_native() {
	mv -f "$LIVE_JAR.akbnew" "$LIVE_JAR" || return 1
	if mv -f "$LIVE_GAL.akbnew" "$LIVE_GAL" &&
	   mv -f "$HMI_SH.akbnew" "$HMI_SH" &&
	   mv -f "$AKB_SAL.akbnew" "$AKB_SAL"; then
		return 0
	fi
	echo "Could not switch receivers. Restoring the previous installation."
	mv -f "$HMI_SH.akbprev" "$HMI_SH" || KEEP_PREV=1
	mv -f "$LIVE_GAL.akbprev" "$LIVE_GAL" || KEEP_PREV=1
	if [ -f "$LIVE_JAR.akbprev" ]; then
		mv -f "$LIVE_JAR.akbprev" "$LIVE_JAR" || KEEP_PREV=1
	else
		rm -f "$LIVE_JAR"
	fi
	return 1
}

akb_native_activate() {
	LIVE_JAR=$JAR_DIR$JAR
	LIVE_GAL=$GAL_DIR/$GAL
	if [ ! -s "$PQ_HELPER" ] || [ ! -f "$AKB_SAL" ] || [ ! -f "$LIVE_GAL" ] ||
	   ! grep -q akb_restore_carlife /tsd/etc/persistence/esd/scripts/deactivate_aatokombi.sh ||
	   akb_dm_installed; then
		echo "Aborted. Requires CN PQ helper, SAL, GAL and matching recovery scripts without the AA map hook."
		return 1
	fi
	for file in "$LIVE_JAR" "$LIVE_GAL" "$HMI_SH" "$AKB_SAL" "$AKB_GUARD"; do
		if [ -e "$file.akbprev" ] || [ -e "$file.akbnew" ] || [ -L "$file" ]; then
			echo "Aborted. Check previous install or link at $file."
			return 1
		fi
	done
	for file in "$AKB_SAL_BU" "$GAL_BU" "$BU"; do
		if [ -L "$file" ] || [ -e "$file.new" ] || [ -L "$file.new" ]; then
			echo "Aborted. Check previous backup at $file."
			return 1
		fi
	done
	trap 'rm -f "$AKB_PQ_GAL" "$AKB_PQ_SAL"' EXIT
	rm -f "$AKB_PQ_GAL" "$AKB_PQ_SAL"
	akb_prepare_pq && [ -s "$AKB_PQ_SAL" ] || {
		echo "Aborted. No native CarLife image. Check the SD package and firmware."
		return 1
	}
	. /tsd/etc/persistence/esd/scripts/util_mount.sh
	KEEP_PREV=0
	HAD_SAL=0
	[ ! -f "$AKB_SAL_BU" ] || HAD_SAL=1
	RESULT=1
	if akb_stage_native && akb_commit_native; then
		RESULT=0
	elif [ "$HAD_SAL" = 0 ] && [ "$KEEP_PREV" = 0 ]; then
		# The last rename did not happen. Do not leave a false installed marker.
		rm -f "$AKB_SAL_BU" "$AKB_GUARD"
	fi
	for file in "$LIVE_JAR" "$LIVE_GAL" "$HMI_SH" "$AKB_SAL" "$AKB_GUARD"; do
		rm -f "$file.akbnew"
		[ "$KEEP_PREV" = 1 ] || rm -f "$file.akbprev"
	done
	rm -f "$GAL_BU.new" "$BU.new" "$AKB_SAL_BU.new"
	. /tsd/etc/persistence/esd/scripts/util_mount_ro.sh
	if [ "$RESULT" != 0 ]; then
		echo "Aborted. SAL was not replaced. Check storage and any .akbprev files."
		return 1
	fi
	echo "Completed. AA and native CarLife installed. Please reboot the unit."
}

. /tsd/etc/persistence/esd/scripts/activate_aatokombi.sh
