# MIB STD2 Toolbox for PQ and ZR

**English** · [简体中文](README.zh-CN.md) · [Plugins and desktop tools](tools/) · [GitHub Actions](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox-cn/actions/workflows/build.yml)

MIB STD2 Toolbox adds a `MIBSTD2_Toolbox` entry to the Green Engineering Menu (GEM) on TechniSat and Preh head units. It lets you inspect system information, back up files, customize the interface and restore saved resources.

This fork of [olli991’s Toolbox](https://github.com/olli991/mib-std2-pq-zr-toolbox) adds English and Simplified Chinese builds and extensions for the Chinese-market Volkswagen PQ platform. The base package and optional plugins have different firmware requirements.

## Compatibility

- **Supported hardware** includes TechniSat and Preh MIB STD2 PQ and ZR units. Delphi MIB2 STD and Harman MIB2 HIGH are incompatible.
- **Firmware** can be identified by holding **MENU** and opening `Service Mode → Software Update`. Check the full train, such as `MST2_CN_VW_PQ_P0478T`, against the manufacturer and part number on the unit label.
- **GEM** requires developer mode in the adaptations of control unit 5F. The GEM version appears in the upper left corner of `Testmode → Green Engineering Menu`.

**Back up the unit before making changes.** Work while parked and keep the power supply stable. An interrupted write or incompatible system file can leave the unit unable to start.

## Get the Toolbox

Open [Build Toolbox SD package](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox-cn/actions/workflows/build.yml), select **Run workflow** and choose `en` or `zh-CN`. Download the artifact from the completed run and extract the outer archive. The installer is the inner `MIBSTD2_Toolbox-*.zip` with a matching `.sha256` file. GitHub source archives are unsuitable for installation.

Each package contains one menu language. To change it, update the Toolbox with the other package. Automatic builds use English. Chinese font coverage and layout still need verification on the head unit.

## Installation and updates

Extract the installer to the root of a writable FAT32 SD card. Check that `cpu/`, `toolbox/`, `custom/` and `metainfo2.txt` are directly at the root. Leave at least 1 GB free for backups.

**First installation** on compatible dual-slot navigation units uses SD1 and `Service Mode → Software Update → MIBStd2_Online_Approval`. For firmware 01xx or 02xx with GEM 3.x, first replace the card’s root `cpu/` directory with `toolbox/gem/cpu/`. Skip this replacement for GEM 4.x and later.

Some variants, including 5C0035684F and certain 5F003587* and 5QA035874* units, may reject SD installation. If the update is unrecognized or incompatible, stop and leave the signed manifest unchanged. See [alternative installation methods and troubleshooting](INSTALL.md) for single-slot units and other installation options.

**Updates** replace the existing Toolbox menus and scripts. Back up custom files first. Choose `MIBSTD2_Toolbox → Update_and_Uninstall → Update Toolbox from SD card or USB drive` without uninstalling. Reopen GEM and check the welcome screen version.

**Removal** deletes the Toolbox menus and scripts. Restore any modified files and settings separately before uninstalling.

## Plugins and desktop tools

The [plugin directory](tools/) lists supported versions, installation guides, build requirements and recovery instructions. A menu entry alone does not mean its optional files are included in the base package.

| Directory | Purpose |
| --- | --- |
| [Firmware comparison](tools/firmware-diff/) | Compare installed files against stock firmware |
| [Offroad logger](tools/offroad/) | Record vehicle data and values shown by the power monitor |
| [AAtoKombi](tools/aatokombi/) | Display navigation prompts in the instrument cluster |
| [PQ Climate](tools/climate/) | Experimental climate control interface for PQ |
| [Desktop tools](tools/#电脑端工具) | Work with skins, startup graphics and Bluetooth media logs |

## Build from source

From a Git checkout with Python 3, run `python3 -B tools/offroad/package.py dist --lang en` or substitute `zh-CN`. The packager reads the base files from Git `HEAD`, applies the selected [translations](tools/offroad/locales/zh-CN.json) and verifies both GEM manifests. See the [build workflow](.github/workflows/build.yml) for automated tests.

## License

The Toolbox uses the [MIT license](LICENSE). The [AAtoKombi adaptation](tools/aatokombi/) follows [MrGame11’s original project](https://github.com/MrGame11/mib-std2-AAtoKombi) under [CC BY-NC 4.0](tools/aatokombi/LICENSE.md).
