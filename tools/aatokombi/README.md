# AAtoKombi 国行 PQ 0478 适配

适用版本为 `MST2_CN_VW_PQ_P0478T`，包括装了 ZR 0478 HMI 的 PQ 车机。长按 MENU，在 `Service Mode → Software Update` 核对完整版本号。原生 ZR 车机不在适配范围内。

**原生 CarLife 暂停实车使用。** 在 PQ 车机搭配 ZR 0478 HMI、ColorOS Car+ 和高德的测试中，开启“HUD 显示导航信息”后，仪表显示了路名和转向箭头。连续转向时发生过互联服务崩溃和车机重启。已用 `Disable AAtoKombi` 移除测试版，回读确认 SAL 和 GAL 均与原厂文件相同。请勿从之前的 SD 卡重新启用该版本。

崩溃时程序停在原生接收层校验共享内存的循环。当前源码保留 CLN1 的校验算法，将该函数改用 ARM 指令集。新旧两版在模拟器中都能通过连续交替转向回放，尚未复现实车异常，不能据此确认已修复。后续验证应在可恢复的台架进行。

仪表扩展使用 AA 已有的输出通道。上方的 `TurnToInfo` 只显示路名，距离通过独立的 `DistanceToNextManeuver` 属性发送。实车观察到箭头下方有 `@ =`，尚未确定原因。

## 选择安装方式

| 绿菜单入口 | 用途 |
| --- | --- |
| `Enable AAtoKombi + native CarLife (CN PQ 0478, replaces SAL)` | 安装本次的原生接收层、AA 接收库和共用的 Java 仪表插件。可从国行 pq.5 升级 |
| `Enable AAtoKombi` | 保留旧方式，CarLife 只用 Java DSI 监听。已装原生接收层时先停用再切回此方式 |
| `Disable AAtoKombi` | 一起停用，恢复原车接收程序 |

**实验版本。** 新入口会替换 `/tsd/bin/sal/tsd.mibstd2.sal.main`。这是手机互联服务的主程序，异常可能导致互联失效或车机反复重启。建议先在有恢复条件的台架验证。车机已通过安装文件校验及启动脚本还原预演。当前源码改动仅做了离线验证。工具不修改系统签名策略、cpu.conf 或手机设置。

## 安装

Actions 基础包只有菜单。请使用本地生成的 `MIBSTD2_Toolbox-PQ-P0478T-AAtoKombi.zip`，确认其中有 `custom/java/AAtoKombi.jar` 和 `custom/sal/PreparePQ.jar`。不要混入其他版本的插件、接收库或地图扩展。

1. 停车、保持供电稳定。若功率记录器仍在运行，先停用，看到 `RESTORED` 后重启。若安装了其他仪表导航插件，先按其说明还原。
2. 把完整包解压到 FAT32 SD 卡根目录，只插这一份。已安装 Toolbox 的车机进绿菜单选 `Update_and_Uninstall → Update Toolbox from SD card or USB drive`。重新打开绿菜单。更新菜单不会自动启用插件。
3. 在 `Customization → Navi` 选 `Dump files (stock libgal, HMI, DisplayManager, for building)` 备份。已有备份请保留。导出目录含设备信息，留在自己电脑上。新入口会在车机单独备份原厂 SAL。
4. 在同一页选带 `native CarLife` 的新入口。即使原来已安装 AAtoKombi，也需要执行一次新入口。无需打开双导航。看到 `Verified P0478T SAL and CarLife receiver.` 表示预检通过。等待 `Completed. AA and native CarLife installed.` 后完整重启。中间不要返回、拔卡或断电。

`Matched HMI classes: ZR P0478T on PQ.` 表示识别到了 ZR 的 HMI，属于正常情况。出现 `Aborted` 请保留报错。遇到 `Original SAL does not match` 或 `Unrecognized live SAL` 时保留当前程序和备份，避免手工替换。

## CarLife 日志

在台架上测试时，先连接 ColorOS Car+，再启动高德路线引导。原生消息在 15 秒内有效。仅在手机持有导航、车机持续报告静止且轮询正常时，保留此前已验证过的提示。恢复行驶或静止信号丢失后，过期提示随即清除。停止引导、断开手机或原车导航接管时也应清除。

**车机重启前**在 `Customization → Navi` 选 `Export CarLife navigation log`。看到 `Saved CarLife navigation log` 后，文件在 SD 卡 `dump/carlife/<日期时间>.log`。原始日志位于 `/dev/shmem/carlife-nav.log`，写到 128 KiB 后从头覆盖。导出的插件日志不含路名、坐标或车辆序列号。

| 日志内容 | 含义 |
| --- | --- |
| `attach`、`poll started` | Java 插件加载，仪表轮询开始 |
| `registered=true` | 本次开机出现了原生注册标记。若为 false，核对新入口、完整重启及内存盘写入权限 |
| `native subscription` | 视频启动后查询手机支持的模块，根据应答的 `mask` 发送订阅。发出请求不保证手机会发送转向 |
| `native callback` | CLD3 的 `raw10030` 统计下一转向消息头，`calls` 统计原生回调。另计模块状态 `status10026` 和辅助信息 `guide10047` |
| `native shm` | `ok` 是写入成功次数。写入失败看 `failed`、`lastError`、`errno` 和 `bytes`，完整记录为 232 字节 |
| `native ready CLN1` | Java 已创建接收文件，只说明读取端就绪 |
| `native nextTurn seq=… action=… kind=… meters=… start=…` | 原生回调已交付转向。动作 1 为开始，2 为更新，3 为停止。start 为开始序号，-1 表示停止或无效 |
| `owner=0` | 归属未知，必须在同次连接收到开始消息。归属 1 或 `builtIn=true` 时原车导航优先，2 表示手机 |
| `callbacks=0` | 旧 DSI 接口未收到转向。原生路径正常时也可以是 0 |
| `subscribe requested attr=7,9`、`videoAvailable`、`nextTurn valid=…` | 旧 DSI 的订阅请求、视频状态及转向回调。视频回调无法证明转向可用 |
| `native clock mismatch` | 若 QNX 时间戳领先 Java 计时器或两者相差一天以上，使用上一次成功轮询的时间估计新记录的年龄。重读相同序号不会延长显示 |
| `native stale`、`native unsupported` | 记录过期或图标未知。原生记录通常 15 秒过期，已确认停车保持时除外。旧 DSI 记录 90 秒过期 |
| `native mailbox unavailable` | 读写端未能交换完整记录，Java 会重试 |
| `native standstill hold` | 确认静止，保留已有提示。`standstill=1` 表示静止，0 表示移动，-1 表示未确认 |
| `pq distance fid=18` | 依次记录输入米数、格式化值、单位、进度条和车机端发送返回值。单位 0 的编码 1000 对应 100 米。返回成功无法证明仪表已正确显示。未成功时仅补发一次距离 |
| `publish pqNav`、`publish pqMedia` | 尝试刷新 PQ 导航页或媒体页。若见 `BAP failed` 请保留前后日志 |
| `drop`、`clear`、`unsubscribe` | 忽略无效状态、清掉引导或断开监听 |

## 数据链路与验证范围

P0478T 原厂命令通道有下一转向消息体的解码器，但消息头分发遗漏了 `0x10030`。CLD3 补上此分支，清除上一次的消息类型，并丢弃声明条数与实际条数不符的模块状态列表。旧版接收计数为零时，无法判断手机是否发送了转向。新版可依次核对消息头、原生回调、共享内存写入、Java 读取和仪表输出。

每次连接在 `/dev/shmem/carlife_nav` 建立独立的 232 字节记录。ARM 回调写入序号、路线开始标志、时间、方向、路名和剩余距离。HMI 每 300 毫秒检查会话、校验值和时效，沿用 `routeCarLife` 和 AA 的 BAP 输出。断开或原车导航接管时清除共享文件。字段 5 用于转向距离，字段 4 不作全程剩余里程，不依赖字段 6。图标映射参考 [HyperCar 的 CarLife 定义](https://github.com/fw867/hypercar/blob/7a67d3b1640097388649bcedbc95e9fbd470271f/app/src/main/java/io/github/hypercar/navigation/CarWithNavigation.kt)，待实车验证。文件标志见 [OpenQNX fcntl.h](https://github.com/vocho/openqnx/blob/master/trunk/lib/c/public/fcntl.h)。

## 停用和恢复

在 `Customization → Navi` 选 `Disable AAtoKombi`，确认还原后完整重启。升级固件、换回旧版 Toolbox 或卸载前先停用。SAL 主程序旁的 `.aatokombi.bak` 备份和 `.aatokombi.jar` 校验助手供无卡恢复使用。停用时先检查备份和当前 SAL，发现其他版本会停止。AA 原库备份在 `/tsd/lib/sal/gal/libext.google.gal.receiver.so.aatokombi.bak`。恢复失败时请保留备份和错误日志。

本版的关闭脚本会尝试去掉仪表插件和应急恢复命令。仅当结果与车上的 `runHMI.sh.bak` 完全一致时，才会一并移除应急恢复命令。若另有改动或缺少启动备份，只移除插件加载行，保留其他改动和应急恢复入口。此操作保留 Toolbox 和原有固件版本。

如果无法进入绿菜单，可在另一张 FAT32 卡根目录建名为 `reset` 的空文件，插入 SD1 或 SD2 后重启。该方式依赖 HMI 启动脚本能运行，系统未启动到 HMI 时无法保证生效。它还会尝试停用其他 HMI 插件并还原启动脚本，可能影响其他定制项。请保留卡上的 `reset.log`。

## 兼容性

测试用的是国行 PQ 导航固件 `3G0919360JM` 和 PQ、ZR 两版 `H29.319.93`。安装时按原厂位置核对 HMI 中的 19 个覆盖类和 8 个依赖类。安装助手在内存盘用车机原件及差异数据生成接收库和 SAL。构建只接受 SHA-256 为 `e6f91d7761a47d21cd29fc0bbb1eec888a96e50f59636a598583842ef345caa6` 的原厂 SAL。上车使用 J9 支持的 SHA-1 核对文件。

## 来源和许可

AAtoKombi 来自 [MrGame11/mib-std2-AAtoKombi](https://github.com/MrGame11/mib-std2-AAtoKombi/tree/1d36ae3171f11e0e8ad2f6572cbec94c212197c4)，基于 [kkrvch 的 Kombibridge](https://github.com/kkrvch/mib-std2-kombibridge) 和 [adi961 的 Android Auto 仪表项目](https://github.com/adi961/mib2-android-auto-vc)。本目录中的 AAtoKombi 适配代码及补丁沿用上游 [CC BY-NC 4.0](LICENSE.md)，仅供非商业使用。修改涉及 Java 内部类引用、异常声明、原厂常量、原车导航路名接口、CarLife 转向提示和国行固件打包。请保留本说明及许可文件。原厂固件和接收库不在此许可范围内。

## 本地编译

将原厂输入复制到 `.firmware-work/` 下的独立目录。需要 `MIBHMI.jxe`、用 [jxe2jar](https://github.com/n0Live/mib-std2-kombibridge-pr/tree/07443def18ee023467c7d701268f1eaa74424ff4/tools/jxe2jar) 转出的 `MIBHMI.jar`、J9 Foundation 的 `classes.zip`、`runHMI.sh`、`tsd.mibstd2.sal.main` 和 `libext.google.gal.receiver.so`。另用 `--zr-hmi` 指定原厂 ZR 0478 的 `MIBHMI.jxe`。

在 Linux 下准备 JDK 8、JDK 21、ksh、clang、lld、Python 3、Unicorn 2 和 pyelftools。让 `PATH` 里的 `javac` 指向 JDK 8，`JAVA_HOME` 指向 JDK 21。构建脚本从上面链接的 AAtoKombi 仓库取指定提交，在临时目录应用 `P0478T.patch` 和 `carlife/` 下的改动。

```sh
python3 -B tools/aatokombi/build.py --source /path/to/mib-std2-AAtoKombi --firmware /path/to/pq-inputs --zr-hmi /path/to/zr-0478/MIBHMI.jxe
python3 -B tools/offroad/package.py dist/carlife-native --with-aatokombi --local-menu
```

已有 pq.5 本地构建时，也可将 `--source /path/to/mib-std2-AAtoKombi` 换成 `--upgrade /path/to/ecj-3.33.0.jar`。在输入目录中另放原来的 `AAtoKombi.jar`、`PreparePQ.jar` 和上述固定上游提交的 `AANavReader.java`、`mqbpq/navsd/functions/DistanceToNextManeuver.java`（只保留文件名），按固定摘要校验后复用 AA 部分。该模式允许使用类指纹匹配的实车 ZR HMI 导出件。两个构建方式都执行 ARM 合成转向回放、Java 输出及安装恢复测试。离线测试模拟 QNX 文件调用、部分 Protobuf 辅助函数和仪表接口，未启动完整车机系统。

打包时 `--local-menu` 同步两棵菜单、校验清单、导航说明与对应的 Offroad 文件。其余基础文件取自 Git 的 `HEAD`。固件、JAR 和带插件的 ZIP 只在本地使用。

Actions 用 `python3 -B tools/aatokombi/build.py --ci` 编译安装助手，拿模拟数据测试安装脚本。公开包只带菜单、脚本和说明。
