# PQ 0478 越野仪表与功率监视器记录器

适用于 `MST2_CN_VW_PQ_P0478T`，包括使用 ZR 0478 HMI 的 PQ 车机。已用实车导出的 HMI 类库、原厂 PQ 和 ZR 启动文件及模拟车辆服务完成离线测试，尚未实车验证。记录器需要可写的 SD1 或 SD2，不能把日志写到 USB 盘。

记录器独立订阅车机 DSI 车辆服务，同时读取越野仪表和功率监视器使用的显示模型。能够比较车机提供的字段、量程和页面输入。无法从这份记录直接确定具体 CAN ID、网关转发表或某个原厂模块是否订阅成功。记录器不发送原始 CAN 帧，不调用车辆控制接口。

**会临时改动车机启动文件，有导致 HMI 启动异常的风险。** 只在停车、供电稳定时操作。首次建议先原地录 30–60 秒，确认能采到转角再安排路试。保留原来的 SD 卡和原有工具脚本。

## 完整 Toolbox 安装包

1. 从 [Releases](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox/releases) 下载 `MIBSTD2_Toolbox-PQ-P0478T.zip`，校验随附的 SHA-256，将内容解压到单独的可写 FAT32 卡根目录。使用可用空间超过 1 GB 的卡。保留 `custom/java/PQOffroad.jar.gz` 的压缩格式和目录结构。
2. 已装 Toolbox 时，执行 `Update_and_Uninstall → Update Toolbox from SD card or USB drive`，完成后重新打开绿色菜单。自定义绿菜单和脚本请事先备份。首次安装先核对项目根目录 README 中的机型、GEM 版本及安装要求。仅安装或更新 Toolbox 不会自动启用记录器。
3. 在 `Customization → HMI patches` 点击 `Enable Offroad Logger`。看到 `ARMED` 后保留 SD 卡并完整重启。若有两个卡槽，只保留一张带记录器的卡。记录会跨页面运行，最多约 15 分钟或 24 MiB。记录器和 AAtoKombi 都会修改启动脚本，在记录器还原之前不要安装、更新或卸载 AAtoKombi。
4. **停车后选择 `Disable Offroad Logger`**。即使已经超时，也需要这一步来移除启动改动。看到 `RESTORED` 后重启车机，正常弹出 SD 卡。在电脑上查看 `dump/offroad/数字会话号/`。启用后未重启就停用会取消本次记录。

## 可选的独立脚本包

已有 Toolbox、希望沿用原菜单时可以单独使用 [两文件脚本包](PQ-Offroad-P0478T.zip)。与完整安装包任选一种，不要把两种包混放在同一张卡上。

1. 将压缩包内的 `toolbox.sh` 和 `PQOffroad.jar.gz` 放在一张单独的可写 FAT32 卡根目录，后一个文件保持压缩。建议留出 32 MB 空闲空间。只插一张带 `toolbox.sh` 的卡，避免 Toolbox 先执行另一个脚本。不要走固件更新菜单。
2. 在绿色工程菜单中进入 `mibstd2_toolbox → Tools → Run toolbox.sh script from the root of the Toolbox drive`。等待显示 `ARMED`。如果提示 `ERROR`，请保留错误原文。不要强行跳过固件检查。
3. 保持 SD 卡插入，完整重启车机。记录器只在下一次正常启动时加载，最多等 120 秒找卡，找到对应会话后自动记录。进入越野页面，在停车时确认转角随方向盘变化，再切换到功率监视器对照。记录跨页面持续进行，行驶中无需操作。约 15 分钟或 24 MiB 时自动停止写入。
4. **停车后再次执行同一入口**，即使超时也要执行这一步。它请求停止、显示统计并移除启动改动。看到 `RESTORED` 后重启车机，等车机启动完成后按正常流程弹出 SD 卡。若在第 2 步后尚未重启就再次执行，会取消记录。
5. 在电脑上打开 `dump/offroad/数字会话号/`。保留包含 `DONE` 的完整会话。多次记录各用一个目录。需要分享时可以只提供 CSV、`environment.txt`、`status.txt` 和 `DONE` 或 `FAILED`，无需发送 `runHMI.before`。记录包含时间、车速、转角、海拔和航向，未采集 VIN、街名或经纬度。

## 怎么判断有没有录到

- `RESTORED` 只确认启动脚本已还原。`DONE` 表示写入线程正常结束。先看 `valid14` 和 `Wheel changed`。前者大于 0 且后者为 `yes`，说明采到了转角变化。若只看到 `No valid DSI 14 samples`，无法判断功率是否为零。
- `Nonzero power/boost` 分别统计有效回调中功率和绝对压力的非零次数。`Nonzero max kW/boost` 对应上限。斜杠分隔两个计数。单个字段还要看 `options.csv`。`dropped` 表示队列满时未收下的回调数。
- `FAILED` 记载写入或运行异常的类型。只有 `RUNNING` 且没有结果文件，可能是异常重启、拔卡或 SD 写入失败。`RUNNING` 是启动标记，正常停止后也会保留。只有 `ARMED` 时请先检查启动、卡槽和挂载情况。标记为 `Cancelled` 表示一次性启动条件尚未触发。

| 文件 | 内容 |
| --- | --- |
| `environment.txt` | 启用时读到的软件串、启动脚本版本及变体注释、两个 HMI 模块版本、脚本是否包含 `isPQVariant` 启动参数。空值表示未读到。仅反映启动配置，不能据此确定实际加载的 JXE |
| `dynamic.csv` | DSI 14 的全部 27 个字段。两个车速各拆成数值、状态、单位。重点对照 `wheelAngle`、`currentOutputPower`、`absChargingAirPressure`、两轴加速度、转速和扭矩 |
| `options.csv` | DSI 12、16 和仪表 4 中有关字段的 `state`、`reason`。选项状态 0 表示未提供，1 表示暂不可用，2 表示正常 |
| `limits.csv` | DSI 17 的最大功率、最大绝对压力、最大扭矩、排量、喷射类型 |
| `temperatures.csv` | 仪表 64 和 63 的油温、水温及状态和单位。温度本身的 `state=1` 表示有效 |
| `model.csv` | 约每 200 毫秒读取显示模型。含转角、海拔、罗盘角度、油水温、车速、功率、压力、G 值、量程及有效位。罗盘只读导航缓存，未就绪时留空 |
| `status.txt` | 绑定到的服务、空回调、异常及约每 10 秒的计数 |

时间 `time_ms` 取车机系统时钟，可能随 GPS 校时跳变。DSI 文件按收到的回调逐条记录，`flag` 为整次回调有效标志，0 未知、1 有效、2 无效。空对象只记入 `status.txt`，可选子对象缺失时相应列为空。未出现的回调不会补零。显示模型可能仍保留默认值，原始 DSI 数值与模型整数的比例和单位也可能不同。

先以变化的 `wheelAngle` 和 `steeringAngle` 作对照。此版本将前者按整数除以 15。若动态功率或绝对压力随工况变化，页面却为零，接着检查 `limits.csv` 是否收到有效上限，再看 `model.csv` 的 `maxPower`、`maxBoost` 和有效位。若转角在变而功率字段始终为零，优先核对功率的选项状态。不能据此单独判定 7N0 网关有故障。

## 启动改动与恢复

从 pq.5 起，读到 `MST2_CN_VW_PQ_P0478T` 时允许 PQ 和 ZR 模块信息并存、缺失或与启动脚本注释不一致。读不到软件串时，至少要能识别 `hmipq.info` 的 4478045 或 `hmizr.info` 的 4478046。明确读到其他软件串时会退出。两套已验证的启动脚本版本都是 `H29.319.93`，记录器仍检查此版本及组件配置和启动类路径的加载位置。

脚本保留现有组件顺序，只在普通自启动列表末尾的 `StartupManager`（15 号）之前插入 77 号记录器。如果 77 号已被占用、普通自启动列表不唯一或 15 号不在末尾，会在改写系统前退出。无需手动修改模块信息、变体注释或启动参数。

脚本将 `/tsd/hmi/runHMI.sh` 备份到 SD 会话目录的 `runHMI.before`，短暂以读写方式挂载系统分区，在 `/tsd/hmi/.pq-offroad/` 中保存原脚本、独立 JAR 和新增 77 号组件的配置副本。原始 JXE、全局组件配置和其他插件的 `.bak` 文件保持原样。

启动钩子仅在普通启动且成功将 `/tsd/var/pq-offroad.armed` 改名为 `.used` 后加载组件。若首次开机 HMI 异常，停车后再次完整重启，已消耗标记时会走原来的启动路径。再用同一入口清理。若脚本提示还原校验失败，会停止覆盖启动文件，请留存屏幕提示和备份。不要在安装和清理期间更新固件或同时操作其他插件。

## 本地构建

从仓库根目录运行 `python3 -B tools/offroad/build.py`。使用 JDK 21（`JAVA_HOME` 或 mise 的 `java@zulu-21`）、ksh、本地解包的 P0478T 模块和 `firmware/hmi-lab/` 中已转换的 `MIBHMI.jar`、`platform.jar`。编译时使用固件自带 Foundation 1.1 API，检查常量池后输出旧版 J9 所用的 47 版类文件。验证包括桌面 Java 字节码校验、模拟 DSI 回调与显示模型、模拟 SD 卡和启动脚本的安装及还原。包内仅含本项目脚本及记录器类。

## 自动构建与发布

每次向 GitHub 推送分支时，Actions 都会运行 `python3 -B tools/offroad/build.py --ci`。公开 CI 使用测试接口编译，并逐个对比本地原厂库构建的 class 文件。接口替身不会打进安装包。更改 Java 代码后，需用本地固件运行一次不带 `--ci` 的构建，提交同步生成的载荷和脚本。固件不需要上传。

`python3 tools/offroad/package.py dist` 从 Git 的 HEAD 构建可直接解压的安装包和 SHA-256，检查两套 GEM 的文件清单与一致性。Actions 的下载结果包含安装包、校验文件和发布说明，保留 30 天。车机使用内层的 `MIBSTD2_Toolbox-PQ-P0478T.zip`。

在本 fork 的 master 上更新 `tools/offroad/VERSION` 和 `RELEASE.md`，或推送与 VERSION 相同的 v 开头标签，即可发布新预发布版。已存在的版本不会覆盖。也可以在 Actions 页手动运行构建。
