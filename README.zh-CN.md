# MIB STD2 Toolbox 中文使用指南

[English](README.md) · **简体中文** · [下载发布包](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox/releases) · [构建记录](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox/actions/workflows/build.yml)

MIB STD2 Toolbox 在车机的绿色工程菜单（GEM，简称绿菜单）中提供系统信息、文件导出、备份恢复和界面定制功能。本分支基于 [olli991 的上游项目](https://github.com/olli991/mib-std2-pq-zr-toolbox)，增加了原厂固件比对工具和 PQ 越野仪表记录器。

**仅适用于 TechniSat / Preh 的 MIB STD2 PQ 或 ZR 车机。** Delphi 的 MIB2 STD 和 Harman 的 MIB2 HIGH 均不兼容。两个新增工具已在电脑上用中国版 `MST2_CN_VW_PQ_P0478T` 做过离线测试，尚未经过实车验证。

## 先选适合你的用法

| 你的情况 | 下载或准备 | 从哪里开始 |
| --- | --- | --- |
| 已装原版 Toolbox，只想查哪些文件改过 | `PQ-Firmware-Diff.zip` 和与车机版本一致的原厂升级包 | [独立比对](#原厂固件比对)，无需更新 Toolbox |
| 已装 Toolbox，想在绿菜单里使用两个新增工具 | `MIBSTD2_Toolbox-PQ-P0478T.zip` | [更新已有的 Toolbox](#更新已有的-toolbox) |
| 车机上还没有 Toolbox | 先核对机型、软件版本和绿菜单版本 | [首次安装](#首次安装) |
| 想查 PQ 功率监视器为什么显示零值或缺失值 | 完整包或[独立记录器](tools/offroad/PQ-Offroad-P0478T.zip) | [越野仪表与功率监视器记录](#越野仪表与功率监视器记录) |

从 [Releases](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox/releases) 的 **Assets** 下载对应的 ZIP 和同名 `.sha256` 校验文件。GitHub 自动生成的 `Source code` 是源码包，目录结构不适合直接制作安装卡。**发布附件不含原厂升级包。**

> [!WARNING]
> 请停车并保持供电稳定。写入系统文件可能导致车机无法启动，操作前请保留原始备份。比对工具只读车机文件，越野记录器会临时修改启动脚本。安装完整 Toolbox 不会自动启用记录器。

## 确认车机和版本

1. 长按车机的 **MENU**，在 `Service Mode → Software Update` 查看完整软件版本串（Train）。例如 `MST2_CN_VW_PQ_P0478T`。请同时核对主机标签和厂商，仅凭末尾的 `0478` 无法判断兼容性。
2. 绿菜单需要在 **5F 信息电子设备**的匹配设置中启用开发者模式。进入 `Testmode → Green Engineering Menu` 后，在左上角查看 GEM 版本。
3. 已装 Toolbox 时，可在 `MIBSTD2_Toolbox → MIB_Info → Show short system info` 查看主机信息。Toolbox 版本（如 `v1.5.1-pq.1`）、GEM 版本和车机 Train 分别对应不同的软件。选原厂比对包时看 **Train**。

## 更新已有的 Toolbox

1. 备份自己的绿菜单和脚本。更新程序会清理旧版 Toolbox 菜单和脚本目录，无需事先卸载。
2. 将完整包解压到空白、可写的 FAT32 SD 卡根目录。打开卡后应直接看到 `cpu/`、`toolbox/`、`custom/` 和 `metainfo2.txt`。建议至少留出 1 GB 空间存放备份和记录。
3. 插卡后打开绿菜单，进入 `MIBSTD2_Toolbox → Update_and_Uninstall → Update Toolbox from SD card or USB drive`。
4. 等待更新完成，退出并重新打开绿菜单。检查欢迎页版本和 `Tools → Firmware_compare` 入口。使用新增工具时保留配套 SD 卡，脚本会从卡上读取程序。

## 首次安装

### 通过 SD 卡安装

适用于支持服务模式安装的双卡槽导航主机。请先在 [安装清单](metainfo2.txt) 中核对变体号（Variant）及地区。当前清单列出了 `17222`，上游说明仍将 `5C0035684F` 列为例外。**清单包含变体号不能保证某台主机支持首次 SD 安装。** 若主机不识别更新或提示不兼容，请停止操作，保留提示信息。不要修改已签名的清单。

1. 按上节准备完整安装卡。对于 `01xx` 或 `02xx` 固件且 GEM 为 `3.x` 的主机，按上游说明，用卡内 `toolbox/gem/cpu/` 整个目录替换卡根目录的 `cpu/`。GEM 为 `4.x` 或更高时跳过这一步。
2. 打开点火开关，将卡插入 **SD1**。长按 **MENU**，进入 `Service Mode → Software Update`，确认安装项为 `MIBStd2_Online_Approval` 后再继续。
3. 完成后打开绿菜单，查找 `MIBSTD2_Toolbox`。如菜单可见但脚本无法执行，先核对 GEM 版本及上一步使用的 `cpu/` 目录。

### 其他安装方式

单卡槽无导航主机、部分不支持 SD 首装的变体，以及已经具备维护环境的设备，可参考英文说明中的 [控制台安装](README.md#how-to-install-if-you-already-have-serial-console-or-telnet-access-to-your-unit)、[USB2HSD](README.md#how-to-install-without-soldering-with-usb2hsd-cable) 和 [QNX 虚拟机处理 eMMC 备份镜像](README.md#how-to-install-into-emmc-backup-image-with-qnx-virtual-machine)。涉及拆机或镜像写回时，先确认有可恢复的完整备份。

## 原厂固件比对

这个工具用来查找与同版本原厂包内容不同的驱动、应用程序、动态库、JAR、HMI 启动文件和镜像。它在独立进程里运行，不修改车机文件，无需重启。

### 准备比对卡

使用独立版时，将 `PQ-Firmware-Diff.zip` 解压到空白 FAT32 卡根目录。使用完整版时，直接用更新 Toolbox 的那张卡。两种方式都需要新建 `stock/`，把可信的同版本原厂升级包解压到里面。只解开外层压缩包，保留各 CPU 模块的 `.tar.gz`。

```text
SD/
├── toolbox.sh                         仅独立版需要
├── toolbox/utils/FirmwareDiff.jar
├── stock/
│   ├── metainfo2.txt                  原厂升级清单
│   └── cpu/                           保留全部 CPU 模块及目录层级
└── dump/firmware-diff/                运行后生成
```

**原厂清单必须放在 `stock/metainfo2.txt`。** 完整 Toolbox 卡根目录有自己的同名文件，请保留它。两个独立工具都使用 `toolbox.sh`，请分卡使用，每次只插一张带该脚本的卡。

### 运行和查看结果

- **原版 Toolbox** 打开 `Tools → Run toolbox.sh script from the root of the Toolbox drive`。
- **本分支完整版** 打开 `Tools → Firmware_compare → Compare drivers and JARs`。

等待脚本结束，再打开卡上的 `dump/firmware-diff/<日期时间-序号>/`。先看 `summary.txt`。出现 `DONE` 表示检查完成，`PARTIAL` 表示有未核实项目。若没有汇总文件，请查看 `errors.txt`，不要采用中间结果。

| 文件 | 用途 |
| --- | --- |
| `changes.txt` | 只看差异和待检查项。重点看 `MODIFIED`（内容改变）、`ADDED`（新增）和 `MISSING`（缺失） |
| `files.tsv` | 按制表符分列，逐项查看路径、原厂 SHA-1 和车机 SHA-1 |

同样大小的文件也能查出内容差异。发现新增 JAR 或备份文件时，需结合安装记录判断来源。工具按整个文件比对 IFS 等镜像，无法定位镜像内部具体改动的类。它校验原厂 CPU 压缩包的分块校验值，未验证厂商签名。详见[比对范围和错误说明](tools/firmware-diff/README.md)。

## 越野仪表与功率监视器记录

**仅针对 `MST2_CN_VW_PQ_P0478T`。** 记录器同时采集车机 DSI 车辆服务提供的数据和界面使用的显示值，可用于排查功率、增压、G 值或温度异常。它不直接抓取原始 CAN 帧，也不会修复功率显示。

1. 停车后插入完整 Toolbox 卡，进入 `Customization → HMI patches → Enable Offroad Logger`。看到 `ARMED` 后保留 SD 卡并完整重启车机。
2. 首次建议原地记录 30–60 秒，观察方向盘转角是否随操作变化。记录可跨页面进行，约 15 分钟或 24 MiB 后停止写入。
3. **即使已经超时，也要在停车后执行 `Disable Offroad Logger`。** 看到 `RESTORED` 后重启。请保留会话目录中的 `runHMI.before` 启动脚本备份。
4. 在 `dump/offroad/<会话号>/` 查看 `DONE` 和 CSV。先对照 `dynamic.csv` 的 `wheelAngle` 与 `model.csv` 的 `steeringAngle`，确认采到了变化，再检查功率数值、选项状态和量程。没有有效回调时，无法判断功率是否确实为零。

记录器会临时改动 `runHMI.sh`。如果第一次重启后界面异常，一次性标记已消耗时，再次完整重启会跳过记录器。若仍无法进入绿菜单，请保留备份和报错信息。独立脚本的启停方法、恢复步骤及字段含义见[记录器说明](tools/offroad/README.md)。

## 日常使用和备份

| 绿菜单入口 | 主要用途 |
| --- | --- |
| `About` | 查看项目说明、免责声明和历史记录 |
| `MIB_Info` | 查看硬件和软件信息，导出系统日志 |
| `Dump` | 将车机文件导出到卡上的 `dump/` |
| `Customization` | 管理匹配项、绿菜单、按键映射、皮肤、声音和 HMI 插件 |
| `Network` | 查看网络信息和运行连接测试 |
| `Tools` | 比对固件、执行卡上的自定义脚本、收集截图和支持文件 |
| `Update_and_Uninstall` | 更新或卸载 Toolbox |

定制文件时，先用 `Dump` 导出原件，在电脑上修改副本，再把修改后的文件放入 `custom/` 对应子目录，最后通过 `Customization` 导入。使用通用备份流程的脚本会把原文件存到 `backup/<Train>/<序列号>/` 下，遇到已有备份时会跳过。**不要用修改后的文件覆盖备份。**

卸载前，先停用记录器和其他已启用的插件，按需恢复修改过的文件。再执行 `Update_and_Uninstall → Uninstall Toolbox`。卸载脚本负责移除 Toolbox 菜单和脚本，其他改动需要分别恢复。

## 常见问题

**为什么插卡后找不到文件？**

先检查 ZIP 是否多解压了一层目录，再核对卡的写保护开关。独立脚本应位于卡根目录。固件比对工具只扫描 SD1 和 SD2，检测到两份 `stock/metainfo2.txt` 会停止。

**如何备份整个 eMMC？**

使用 `Dump → eMMC content`。完整镜像通常约 7.3 GB，超过 FAT32 的单文件限制。请另备车机能识别、空间充足的 exFAT 或 NTFS 存储介质，并保留未修改的镜像副本。

**如何导出截图和诊断信息？**

长按 **MEDIA** 直到听到确认音，再用 `Tools → Move screenshots from root of all drives to the Toolbox drive` 收集截图。系统信息可从 `MIB_Info → Save extended system info to Toolbox drive` 导出。分享前请检查 VIN、序列号、网络信息和行驶记录。

**遇到 `Unknown file size detected` 怎么办？**

暂停对应操作，记录完整 Train、GEM 版本、菜单路径和报错原文。可以通过 `Tools → Dump support files to SD folder /dump/.../support` 导出支持文件，先在本地检查内容。公开反馈时只附必要且已脱敏的信息。

## 开发与构建

仓库根目录的 `tools/` 存放电脑端工具。车机绿菜单脚本位于 [ESD 脚本目录](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/)，旧版 GEM 的安装副本位于 [toolbox/gem/](toolbox/gem/)。修改菜单或脚本时需要同步两套文件和对应的 `hashes.txt`。

使用 Python 3、JDK 21 和 ksh，在仓库根目录执行以下命令即可复现无原厂固件的离线测试和打包流程。请配置 `JAVA_HOME` 指向 JDK 21。

```sh
python3 -B tools/offroad/build.py --ci
python3 -B tools/firmware-diff/build_diff.py --ci --output dist
python3 -B tools/offroad/package.py dist
```

完整包从 Git 的 `HEAD` 取文件，未提交的改动不会进入该包。[GitHub Actions](.github/workflows/build.yml) 会在推送分支时测试并生成构建产物。此 fork 仅在推送到 `master` 或推送匹配版本的标签时创建预发布版，已有同名 Release 会保留。发布号见 [VERSION](tools/offroad/VERSION)。

### 皮肤和启动画面

请在电脑上操作文件副本。图像脚本需要 Pillow。当前 [extract-mcf.py](tools/extract-mcf.py) 从工作目录读取 `images.mcf`，将图片写入 `Unsorted/`。若同目录有 `imageidmap.res`，还会尝试生成按原路径命名的 `Images/`。重新打包时用 [compress-mcf.py](tools/compress-mcf.py) 指定原文件、新文件和图片目录。

以下命令在仓库根目录解包启动画面，并将修改后的图片打包为新文件。

```sh
python3 tools/extract-startup_x.boot.py startup_x.boot extracted
python3 tools/compress-startup_x.boot.py startup_x.boot startup_new.boot extracted
```

项目采用 [MIT 许可证](LICENSE)。感谢上游作者和贡献者。车机硬件、固件和已安装插件可能影响结果，操作风险由使用者自行承担。
