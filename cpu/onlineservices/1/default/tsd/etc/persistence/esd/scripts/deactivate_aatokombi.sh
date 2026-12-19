#!/bin/ksh
# AAtoKombi (MST2 port) uninstaller — restores the unit to stock.
# Recovery path: runs WITHOUT needing the toolbox SD card. It removes our bootclasspath line and
# the jar, and restores the stock libgal from the on-device backup. It also takes the DisplayManager
# hook (libkb_dm.so) out of cpu.conf and removes AAtoKombi's own Green Engineering Menu, if installed.
JAR_DIR="/tsd/hmi/HMI/jar/"
JAR=AAtoKombi.jar
HMI_SH=/tsd/hmi/runHMI.sh
GAL_DIR=/tsd/lib/sal/gal
GAL=libext.google.gal.receiver.so
GAL_BU=$GAL_DIR/$GAL.aatokombi.bak
AKB_UTIL=/tsd/etc/persistence/esd/scripts/util_aatokombi.sh

echo "This script removes AAtoKombi from the unit."
echo "NOTE: NEVER interrupt the process with -Back- button or by powering off!"
echo

# Mount system partition read/write (util_mount is self-contained; no SD required)
. /tsd/etc/persistence/esd/scripts/util_mount.sh

if [ -f /tsd/bin/sal/tsd.mibstd2.sal.main.aatokombi.bak ]; then
	if [ ! -s "$GAL_BU" ]; then
		echo "Aborted. Missing original GAL. Kept the SAL backup and plugin."
		. /tsd/etc/persistence/esd/scripts/util_mount_ro.sh
		exit 1
	fi
	if ! [ -f "$AKB_UTIL" ] || ! . "$AKB_UTIL" || ! akb_restore_carlife; then
		echo "Aborted. Cannot verify or restore SAL. Kept the backup and plugin."
		. /tsd/etc/persistence/esd/scripts/util_mount_ro.sh
		exit 1
	fi
fi

echo -ne "-- Removing AAtoKombi...\n"
# Remove the shared reset hook only if this undoes exactly the two insertions
# in the original launcher. Other patches can still rely on the reset hook.
akb_remove_boot() {
	if [ -s "$HMI_SH.bak" ] &&
	   awk -v hook='ksh /tsd/etc/persistence/esd/scripts/check_reset.sh &' \
		'$0 != hook && !/AAtoKombi[.]jar/ {print}' "$HMI_SH" > "$HMI_SH.akbnew" &&
	   cmp "$HMI_SH.akbnew" "$HMI_SH.bak" >/dev/null 2>&1; then
		echo "Launcher matches the pre-install backup."
		return 0
	fi
	sed '/AAtoKombi[.]jar/d' "$HMI_SH" > "$HMI_SH.akbnew"
}
if grep -q 'AAtoKombi.jar' ${HMI_SH} 2>/dev/null; then
	akb_remove_boot && [ -s "$HMI_SH.akbnew" ] &&
		ksh -n "$HMI_SH.akbnew" && chmod 755 "$HMI_SH.akbnew" &&
		mv -f "$HMI_SH.akbnew" "$HMI_SH" || {
		echo "Aborted. Could not update the HMI launcher."
		. /tsd/etc/persistence/esd/scripts/util_mount_ro.sh
		exit 1
	}
	echo "Removed AAtoKombi bootclasspath entry from $HMI_SH."
else
	echo "$HMI_SH has no AAtoKombi entry."
fi

if [ -f $JAR_DIR$JAR ]; then
	rm -f $JAR_DIR$JAR
	echo "$JAR removed from unit."
fi

# --- restore the stock GAL receiver library; only drop the backup once the restore verifies ---
if [ -f "$GAL_BU" ]; then
	if [ -s "$GAL_BU" ] && chmod a+rx "$GAL_BU" && mv -f "$GAL_BU" "$GAL_DIR/$GAL"; then
		echo "Restored original GAL receiver library."
	else
		echo "WARNING: GAL restore failed."
		echo "Keeping the backup ($GAL_BU) so you can retry Disable. The unit may still be patched."
		. /tsd/etc/persistence/esd/scripts/util_mount_ro.sh
		exit 1
	fi
else
	echo "GAL receiver library was not patched (nothing to restore)."
fi

# --- DisplayManager hook and AAtoKombi's own menu (helpers come with the toolbox) ---
if [ -f "$AKB_UTIL" ]; then
	. $AKB_UTIL
	if akb_dm_installed || [ -f $AKB_DM_LIB ]; then
		akb_dm_remove
	else
		echo "DisplayManager hook was not installed."
	fi
	if ls /tsd/etc/persistence/esd/aatokombi*.esd /tsd/etc/persistence/esd/scripts/aatokombi_*.sh >/dev/null 2>&1; then
		akb_menu_remove
		echo "AAtoKombi menu removed."
	fi
elif grep -q 'libkb_dm.so' /tsd/etc/system/cpu.conf 2>/dev/null; then
	echo "WARNING: $AKB_UTIL is missing, the DisplayManager hook stays in cpu.conf."
	echo "Reinstall the toolbox and run Disable again."
fi

# Mount system partition read/only
. /tsd/etc/persistence/esd/scripts/util_mount_ro.sh

echo
echo "Completed. Please reboot the unit to apply changes."
exit 0
