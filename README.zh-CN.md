# MIB STD2 Toolbox 中文使用指南

[English](README.md) · [安装和更新](#更新已有的-toolbox) · [车机运行图](#车机运行图) · [绿菜单功能表](#日常使用和备份) · [Actions](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox-cn/actions/workflows/build.yml)

Toolbox 装在车机的绿色工程菜单（GEM）里，能导出文件、做备份、改设置。这个分支基于 [olli991 的 Toolbox](https://github.com/olli991/mib-std2-pq-zr-toolbox)，加了固件比对、功率监视器日志和仪表导航适配。

Toolbox 适用于 TechniSat / Preh 的 MIB STD2 PQ、ZR。Delphi MIB2 STD 和 Harman MIB2 HIGH 不能用。这里新增的功能只用国行大众 `MST2_CN_VW_PQ_P0478T` 做过离线测试。

## 下载

[插件目录与各自的构建说明](tools/README.md) · [PQ 空调菜单实验版](tools/climate/README.md)（单独构建，未实车验证）

| 文件 | 用途 |
| --- | --- |
| `MIBSTD2_Toolbox-PQ-P0478T-Climate.zip` | [本地构建](tools/climate/README.md)的完整空调实验包。通过 [HMI patches](tools/climate/SD.md) 安装、卸载和查状态。Actions 基础包不含空调资源 |
| `MIBSTD2_Toolbox-PQ-P0478T.zip` | Actions 基础包，含[固件比对](#原厂固件比对)和[功率记录器](#越野仪表与功率监视器记录) |
| `PQ-Firmware-Diff.zip` | 已装 Toolbox，只想比对文件。另备同版本的原厂升级包 |
| [PQ-Offroad-P0478T.zip](tools/offroad/PQ-Offroad-P0478T.zip) | 已装 Toolbox，只想录功率、增压和转角 |
| `MIBSTD2_Toolbox-PQ-P0478T-AAtoKombi.zip` | 带 Android Auto 和 CarLife 仪表导航的本地包，见 [AAtoKombi 编译说明](tools/aatokombi/README.md#本地编译) |

解开 Actions 下载的外层压缩包，用里面的 ZIP 和同名 `.sha256` 校验文件。基础包里能看到 `Enable AAtoKombi`，但没有插件 JAR。GitHub 的 `Source code` 也不能直接拿来装车。

写入车机前先备份，停车操作，保持供电稳定。首次安装请先看[机型限制](#首次安装)。

## 确认车机和版本

1. 长按车机的 **MENU**，在 `Service Mode → Software Update` 查看完整软件版本串（Train）。例如 `MST2_CN_VW_PQ_P0478T`。请同时核对主机标签和厂商，仅凭末尾的 `0478` 无法判断兼容性。
2. 绿菜单需要在 **5F 信息电子设备**的匹配设置中启用开发者模式。进入 `Testmode → Green Engineering Menu` 后，在左上角查看 GEM 版本。
3. 已装 Toolbox 时，可在 `MIBSTD2_Toolbox → MIB_Info → Show short system info` 查看主机信息。选原厂包时看 Train，别拿 Toolbox 或 GEM 的版本号去找固件。

## 更新已有的 Toolbox

1. 备份自己的绿菜单和脚本。更新程序会清理旧版 Toolbox 菜单和脚本目录，无需事先卸载。
2. 将 Toolbox 安装包解压到空白、可写的 FAT32 SD 卡根目录。打开卡后应直接看到 `cpu/`、`toolbox/`、`custom/` 和 `metainfo2.txt`。建议至少留出 1 GB 空间存放备份和记录。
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

使用独立版时，将 `PQ-Firmware-Diff.zip` 解压到空白 FAT32 卡根目录。用 Toolbox 菜单比对时，直接用更新 Toolbox 的那张卡。两种方式都需要新建 `stock/`，把可信的同版本原厂升级包解压到里面。只解开外层压缩包，保留各 CPU 模块的 `.tar.gz`。

```text
SD/
├── toolbox.sh                         仅独立版需要
├── toolbox/utils/FirmwareDiff.jar
├── stock/
│   ├── metainfo2.txt                  原厂升级清单
│   └── cpu/                           保留全部 CPU 模块及目录层级
└── dump/firmware-diff/                运行后生成
```

**原厂清单必须放在 `stock/metainfo2.txt`。** Toolbox 卡根目录有自己的同名文件，请保留它。两个独立工具都使用 `toolbox.sh`，请分卡使用，每次只插一张带该脚本的卡。

### 运行和查看结果

- 用独立脚本时，打开 `Tools → Run toolbox.sh script from the root of the Toolbox drive`。
- 用本分支的菜单时，打开 `Tools → Firmware_compare → Compare drivers and JARs`。

等待脚本结束，再打开卡上的 `dump/firmware-diff/<日期时间-序号>/`。先看 `summary.txt`。出现 `DONE` 表示检查完成，`PARTIAL` 表示有未核实项目。若没有汇总文件，请查看 `errors.txt`，不要采用中间结果。

| 文件 | 用途 |
| --- | --- |
| `changes.txt` | 只看差异和待检查项。重点看 `MODIFIED`（内容改变）、`ADDED`（新增）和 `MISSING`（缺失） |
| `files.tsv` | 按制表符分列，逐项查看路径、原厂 SHA-1 和车机 SHA-1 |

同样大小的文件也能查出内容差异。发现新增 JAR 或备份文件时，需结合安装记录判断来源。工具按整个文件比对 IFS 等镜像，无法定位镜像内部具体改动的类。它校验原厂 CPU 压缩包的分块校验值，未验证厂商签名。详见[比对范围和错误说明](tools/firmware-diff/README.md)。

## 越野仪表与功率监视器记录

这套脚本针对 `MST2_CN_VW_PQ_P0478T`，兼容 PQ 和 ZR 0478 两套 HMI 启动文件。记录器把 DSI 车辆服务和 HMI 显示模型的值分开存，方便查功率、增压、G 值和温度。日志只能写入 SD1 或 SD2。

1. 停车后插入可写的 Toolbox SD 卡，进入 `Customization → HMI patches → Enable Offroad Logger`。看到 `ARMED` 后保留 SD 卡并完整重启车机。
2. 原地转动方向盘，等 30–60 秒后在同一菜单点 `Offroad Logger Status`。`RECORDING` 表示日志仍在写入，`DSI14: valid` 表示最近一帧车辆动态数据有效。再次点击可刷新，查询不会停止记录。记录可跨页面进行，约 15 分钟或 24 MiB 后停止写入。
3. **即使已经超时，也要在停车后执行 `Disable Offroad Logger`。** 看到 `RESTORED` 后重启。请保留会话目录中的 `runHMI.before` 启动脚本备份。
4. 打开 `dump/offroad/<会话号>/`。`DONE` 里有采样统计，`environment.txt` 里有 HMI 版本和启动参数。

记录器会临时改动 `runHMI.sh`。如果第一次重启后界面异常，一次性标记已消耗时，再次完整重启会跳过记录器。若仍无法进入绿菜单，请保留备份和报错信息。独立脚本的启停方法、恢复步骤及字段含义见[记录器说明](tools/offroad/README.md)。

## 车机运行图

车机开机时，QNX 通过 `runHMI.sh` 启动 J9，加载中控界面（HMI）。平时看功率监视器不用进绿菜单。图里的两条虚线是记录器取数的位置。

```mermaid
flowchart TD
    car["车辆控制器"] -->|车载总线| dsi["DSI 车辆服务"]
    os["QNX 系统启动"] -->|runHMI.sh| hmi["HMI 人机界面"]
    dsi -->|转角、功率| model["HMI 显示模型"]
    hmi -->|加载| model
    model --> screen["功率监视器"]
    dsi -.->|dynamic.csv| log["SD 卡上的日志"]
    model -.->|model.csv| log

    hmi -->|手动进入| gem["绿菜单 GEM"]
    gem -->|读取 .esd| tb["MIBSTD2_Toolbox"]
    tb -->|菜单控件| settings["读写匹配项"]
    tb -->|脚本读取| report["导出与比对"]
    tb -->|脚本写入| change["换皮肤、装插件"]

    classDef observe fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    classDef toolbox fill:#dcfce7,stroke:#15803d,color:#14532d
    class dsi,model,log observe
    class tb toolbox
```

### 功率一直是 0 kW

先转一下方向盘。`dynamic.csv` 里的 `wheelAngle` 和 `model.csv` 里的 `steeringAngle` 应该都能看到变化。按 `time_ms` 对齐两份日志，再看同一时刻的功率。

- `flag=1` 时，`currentOutputPower` 有变化，页面仍是 0。查 `model.csv` 的 `power`、`powerValid` 和 `maxPower`，再对照 `limits.csv` 的量程。
- 转角在变，`currentOutputPower` 始终是 0。查 `options.csv` 中这个字段的 `state` 和 `reason`。
- 连 `flag=1` 的记录都没有。先看 `status.txt` 和 `DONE`，这次采样还判断不了功率。

记录器读不到原始 CAN 帧。单凭这几份 CSV，无法判断网关有没有转发某条报文。

## 日常使用和备份

查看主机信息和调整匹配项不用插卡。导出、比对、安装插件时，脚本会读写卡上的文件。固件比对可以直接运行，功率记录器要等 HMI 重启才会加载。

| 绿菜单入口 | 能做什么 | 使用条件或影响 |
| --- | --- | --- |
| `About`、`MIB_Info` | 查看项目历史、主机版本、零件号、电压和存储空间，导出系统信息和日志 | 分享前检查 VIN 和序列号 |
| `Dump` | 导出皮肤、启动画面、声音、HMI 等文件到 `dump/` | `Dump all sections` 不含完整磁盘镜像，整盘备份要另选 `eMMC content` |
| `Tools → Firmware_compare` | 找出与原厂包相比新增、缺失或改动的文件 | 需要同版本原厂包，只生成报告，不自动修复 |
| `Customization → Adaptation` | 调整车机的 CAN / BAP 设备列表、总线分配和车辆菜单选项 | 改动前记下原值，修改后重启车机 |
| `Customization → Skins / Sounds / Advanced` | 更换界面图片、文字、铃声、启动画面和电台台标 | 从 `custom/` 写回车机，恢复时需要原件 |
| `Customization → Remap_Buttons` | 将部分实体键改为打开 APP、导航或车辆页面 | 仅支持脚本已适配的按键和固件组合 |
| `Customization → Navi` | 更换地图样式、让手机和内置导航并行，或用 AAtoKombi 在仪表小屏显示转向提示 | 需另编译[插件](tools/aatokombi/README.md)。手机互联和仪表都要支持，国行 PQ 版不带全屏地图 |
| `Customization → HMI_patches` | 恢复超速提醒菜单、显示无线充电状态，或启用越野记录器 | 充电图标需要装好并完成编码的充电器。记录器仅限中国版 PQ P0478T |
| `Network` | 查看 IP、测试联网、开关调试服务 | 部分服务可设为重启后仍开启 |
| `Tools` | 收集截图、清理通讯录和媒体缓存、复制地图和兴趣点（POI） | 清理会删除数据，地图复制会先删除导航卡上的旧地图 |
| `Tools`、`Customization → GreenMenu` | 运行卡上的 `toolbox.sh`，或安装自定义菜单和脚本 | 脚本可改写系统文件，更新 Toolbox 前先备份自定义内容 |
| `Tools`、`Customization → Advanced` | 提供软件更新（SWDL）、功能授权（SWaP）和组件保护（CP）相关补丁，以及 HMI 等文件的替换和恢复 | 补丁只适配部分固件。写错系统文件可能导致车机无法启动 |
| `Update_and_Uninstall` | 更新或卸载 Toolbox 菜单和脚本 | 卸载不会自动还原匹配项、资源或插件 |

定制文件时，先用 `Dump` 导出原件，在电脑上修改副本，再把修改后的文件放入 `custom/` 对应子目录，最后通过 `Customization` 导入。使用通用备份流程的脚本会把原文件存到 `backup/<Train>/<序列号>/` 下，遇到已有备份时会跳过。**不要用修改后的文件覆盖备份。**

卸载前，先停用记录器和其他已启用的插件，按需恢复修改过的文件。再执行 `Update_and_Uninstall → Uninstall Toolbox`。卸载脚本负责移除 Toolbox 菜单和脚本，其他改动需要分别恢复。

## 常见问题

### 插卡后找不到文件

先检查 ZIP 是否多解压了一层目录，再核对卡的写保护开关。独立脚本应位于卡根目录。固件比对工具只扫描 SD1 和 SD2，检测到两份 `stock/metainfo2.txt` 会停止。

### 备份整个 eMMC

使用 `Dump → eMMC content`。完整镜像通常约 7.3 GB，超过 FAT32 的单文件限制。请另备车机能识别、空间充足的 exFAT 或 NTFS 存储介质，并保留未修改的镜像副本。

### 导出截图和系统信息

长按 **MEDIA** 直到听到确认音，再用 `Tools → Move screenshots from root of all drives to the Toolbox drive` 收集截图。系统信息可从 `MIB_Info → Save extended system info to Toolbox drive` 导出。分享前请检查 VIN、序列号、网络信息和行驶记录。

### `Unknown file size detected`

先别继续写入。记下 Train、GEM 版本和出错的菜单，在 `Tools → Dump support files to SD folder /dump/.../support` 导出诊断文件。发到公开帖前去掉 VIN 和序列号。

## 开发与构建

### 选择工具箱语言

在 GitHub 的 **Actions → Build Toolbox SD package → Run workflow** 中选择分支，将 **工具箱语言** 设为 `zh-CN`（简体中文）或 `en`（英文，默认），运行后在 **Artifacts** 下载带语言标识的产物。解压产物后使用其中的 `MIBSTD2_Toolbox-*.zip` 制作安装卡。手动构建不发布 Release，推送和标签构建沿用原英文包。

在仓库根目录运行以下任一命令。每次只生成所选语言的安装包和对应的 SHA-256 校验文件。

```sh
python3 -B tools/offroad/package.py dist --lang zh-CN
python3 -B tools/offroad/package.py dist --lang en
```

文件名分别以 `-zh-CN.zip` 和 `-en.zip` 结尾。省略 `--lang` 时沿用原英文包和原文件名。语言选项也可与 `--with-aatokombi`、`--with-climate` 搭配。换语言时用目标语言包更新工具箱，车机上没有语言开关。

中文版使用 UTF-8，尚未实车验证 GEM 的中文字形和行宽。建议保留英文包。页面标识（如 `MIB_Info`）、按键名、诊断状态码、原厂扩展菜单和独立插件的内部输出保留原文。

英文菜单和脚本直接作为原文。[简体中文词表](tools/offroad/locales/zh-CN.json) 的 `menu` 对应显示文字，`script` 对应脚本的完整提示语。打包时读取本地词表，在内存中更新两套 GEM 文件及其校验清单，未匹配的内容保留原文。修改词条时保留变量和转义符，运行 `python3 -B tools/offroad/test/package_languages.py` 检查成品。

### 构建与测试

仓库根目录的 `tools/` 存放电脑端工具。车机绿菜单脚本位于 [ESD 脚本目录](cpu/onlineservices/1/default/tsd/etc/persistence/esd/scripts/)，旧版 GEM 的安装副本位于 [toolbox/gem/](toolbox/gem/)。修改菜单或脚本时需要同步两套文件和对应的 `hashes.txt`。

使用 Python 3、JDK 21 和 ksh，在仓库根目录执行以下命令即可复现无原厂固件的离线测试和打包流程。请配置 `JAVA_HOME` 指向 JDK 21。

```sh
python3 -B tools/offroad/build.py --ci
python3 -B tools/firmware-diff/build_diff.py --ci --output dist
python3 -B tools/aatokombi/build.py --ci
python3 -B tools/offroad/package.py dist
```

[Actions](.github/workflows/build.yml) 从 Git 的 `HEAD` 打基础包，版本号取自 [VERSION](tools/offroad/VERSION)。要把本地编译的 AAtoKombi 一起打进去，运行 `python3 -B tools/offroad/package.py dist/local --with-aatokombi`。两个 JAR 放在 `tools/aatokombi/`，不要提交。

### 皮肤和启动画面

请在电脑上操作文件副本。图像脚本需要 Pillow。当前 [extract-mcf.py](tools/mcf/extract-mcf.py) 从工作目录读取 `images.mcf`，将图片写入 `Unsorted/`。若同目录有 `imageidmap.res`，还会尝试生成按原路径命名的 `Images/`。重新打包时用 [compress-mcf.py](tools/mcf/compress-mcf.py) 指定原文件、新文件和图片目录。

以下命令在仓库根目录解包启动画面，并将修改后的图片打包为新文件。

```sh
python3 tools/startup/extract-startup_x.boot.py startup_x.boot extracted
python3 tools/startup/compress-startup_x.boot.py startup_x.boot startup_new.boot extracted
```

## 许可

Toolbox 沿用 [MIT 许可证](LICENSE)。[AAtoKombi 适配代码和补丁](tools/aatokombi/) 沿用 [MrGame11 上游](https://github.com/MrGame11/mib-std2-AAtoKombi) 的 [CC BY-NC 4.0](tools/aatokombi/LICENSE.md)，仅供非商业使用。
