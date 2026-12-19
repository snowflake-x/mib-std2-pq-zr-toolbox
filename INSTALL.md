# Alternative installation methods and troubleshooting

See the [project overview](README.md) for compatibility, SD installation and updates. Back up the unit before writing to it.

## Existing serial console or Telnet access

This method requires an existing maintenance connection. Console and Telnet access are disabled by default.

1. Unzip `MIBSTD2_Toolbox-*.zip` to the root of SD card or USB drive
2. Delete `metainfo2.txt`, this helps to avoid endless reading spinner when connecting USB drive to the unit.
3. Login via console/telnet as root/root
4. Insert SD card or connect USB drive to the unit
5. Enter `mount` to see where inserted card/connected drive is mounted. Usually /media/mp000 is slot SD1, /media/mp001 slot SD2, /media/mp002 port USB1 and so on.
6. Run `ksh /media/mp000/install.sh` to install the toolbox. Old GEM will be automatically updated if found.
7. Open Green Engineering Menu and have fun 🙂

## USB2HSD cable

[Read in mibwiki.one](https://mibwiki.one/doc/mib-std2-toolbox-installation-via-usb2hsd-cable-aka-solderless-method-0Xzt03EC4d)

## Direct eMMC access with a USB card reader and QNX virtual machine

1. Unzip `MIBSTD2_Toolbox-*.zip` to the root of any USB flash drive. Eject and physically disconnect all USB drives.
2. Start Neutrino 6.5 Virtual Machine, insert USB SD card reader into any USB port of the PC/laptop and allow to connect to VM
3. Insert the USB flash drive with the Toolbox to any USB port of PC/laptop and allow to connect to VM
4. Inside VM, open Utilities->Terminal and enter `mount` to see where USB drive with Toolbox is mounted. Normally it will be /fs/usb1.
5. Enter `ksh /fs/usb1/install.sh`
   - **If you encounter VM freezes or I/O errors while copying:** try to create an .iso (via `AnyToIso Lite` as example) from the contents of the toolbox and mount the iso via CD drive. You can then run `ksh /fs/cd0/install.sh`! - OR - use the eMMC backup method.
6. Turn off VM assemble back the unit, Open Green Engineering Menu and have fun 🙂

NOTE: If you do not want to use USB drive but have sshd running inside of the VM and have WinSCP access, just copy `MIBSTD2_Toolbox-*.zip` content to into `/tmp` folder inside VM. And run `ksh /tmp/install.sh`

## Installing into an eMMC backup image with QNX

1. Unzip `MIBSTD2_Toolbox-*.zip` to the root of any USB flash drive. Eject and physically disconnect all USB drives.
2. Make eMMC dump from the unit into raw format for example with USB Image Tool
3. Convert backup image to VMDK format `qemu-img convert -f raw backup.img -O vmdk backup.vmdk`, add it to Neutrino 6.5 Virtual Machine and start it
4. Insert the Toolbox USB flash drive to any USB port of PC/laptop and allow to connect to VM
5. Inside VM, open Utilities->Terminal and enter `mount` to see where USB drive with Toolbox is mounted. Normally it will be /fs/usb0 or /fs/hd10-dos-1.
6. Run `ksh /fs/usb0/install.sh` or `ksh /fs/hd10-dos-1/install.sh`
   - **If you encounter VM freezes or I/O errors while copying:** try to create an .iso (via `AnyToIso Lite` as example) from the contents of the toolbox and mount the iso via CD drive. You can then run `ksh /fs/cd0/install.sh`!
7. Turn off VM and convert VMDK back to raw `qemu-img convert -f vmdk backup.vmdk -O raw new_backup.img`
8. Flash new_backup.img back into eMMC chip, assemble back the unit, Open Green Engineering Menu and have fun 🙂

NOTE: If you do not want to use USB drive but have sshd running inside of the VM and have WinSCP access, just copy `MIBSTD2_Toolbox-*.zip` content to into `/tmp` folder inside VM. And run `ksh /tmp/install.sh`

## Customization and backups

1. Use `dump` menu to copy files from unit's filesystem into corresponding `dump` subfolder on SD card or USB drive
2. Modify those files as you wish and copy into corresponding `custom` subfolder on SD card or USB drive
3. Use `customization` menu to copy modified files back to unit's filesystem

Scripts that use the standard backup routine save original files under `backup/<train>/<serial>/` and skip existing backups. Keep an unmodified copy for recovery.

⚠️ **DO NOT TOUCH FILES IN THE BACKUP FOLDER!!** ⚠️

## Frequently asked questions

### I already installed Toolbox and want to install new version. Do I need to uninstall the old one? What is a proper way to update?

No, you do not need to uninstall. Simply do `update_and_uninstall->Update Toolbox from SD card or USB drive`

### I got unit with part number X. How to know if that is Technisat/Preh/Delphi/Harman?

Google that part number in picture mode and take a look at the label or look for the letter in software version string.
For example MST2_EU_SK_ZR_P0478T. Letter T at the end means it's Technisat/Preh. If there is no letter it's Harman, correspondingly D=Delphi.

### Is Toolbox compatible with non Navi (single SD slot) units?

Yes, but to install you need to use USB2HSD cable or eMMC soldering method or console/telnet installation method.

### I installed Toolbox from SD but when I try to use it does nothing and prints errors!

Your fw is 01xx/02xx with GEM 3.5. Check the [GEM version and SD card layout](README.md#installation-and-updates).

### Why Toolbox does not work with GEM 3.5 or lower?

GEM 3.5 and lower cannot run scripts

### Where to find GEM (Green Egineering Menu) version?

In the top left corner of the Green Engineering Menu screen.

### I already have the Toolbox installed and want to update my firmware from 02xx/03xx to 04xx/05xx/06xx etc version. Will Toolbox remain installed after the update?

Yes, but you need to update fw manually via `Testmode->SWDL->Software Download Manual Download->Start Download`.
Tap on "Select all", open `cpu` or `cpuplus` folder there and untick `esd_sec` module and start the update.
If you forget to untick `esd_sec`, the update will clean /tsd/etc/persistence/esd folder and delete the toolbox.

### How to make screenshots?

Press and hold MEDIA key until you hear confirmation sound

### Where to find screenshots?

In the root folder of SD card. Use `tools->Move screenshots from root of all drives to the Toolbox drive` to collect them in `screenshots` folder on the Toolbox drive.

### After Toolbox installation I got OBD error 1556. How to fix it?

Usually just running `Tools->Clean SWDL history and keep only non-duplicated FW updates` helps. Then reboot the unit and clear OBD2 error.
If the error is still there, long press MENU and enter `Testmode->Green Engineering Menu->debugging->additional debug destination`.
Select where to save the log onto SD or USB. Open the log from SD/USB and look for strings like `SW incompatible`. They will contain the reason of the error.

### Can I make eMMC backup of my unit?

Yes, use `dump->eMMC content (exFAT/NTFS SD card/USB drive + ~7.3 GB free space required)` menu.
As most of the units have 7.3 GB eMMC chips, FAT32 formatted media cannot be used because of 4 GB max filesize limitation.
Also it is strongly recommended to use exFAT/NTFS formatted SD card because USB port on MIB STD2 is capped to 5 MB/s.

### Which firmware trains are currently supported for direct SWDL/SWAP/CP patching?

Look lists for SWDL [here](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/patch_swdl.sh)
SWAP [here](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/patch_swap.sh)
, and CP [here](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/patch_cp.sh)

### Which firmware is supported on button remapping?

You can see this in the files, look for the commented sections. List for:
Traffic -> App [here](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/rb_traffic2app.sh) | Setup -> App [here](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/rb_setup2app.sh) | Info -> App [here](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/rb_info2app.sh) | Setup-> Navigation [here](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/rb_setup2nav.sh)

### I got "**Unknown file size detected**" error

Run `mibstd2_toolbox>tools>Dump support files to SD folder /dump/.../support`.
Review the exported files for VINs, serial numbers and other personal data before sharing a diagnostic report.
