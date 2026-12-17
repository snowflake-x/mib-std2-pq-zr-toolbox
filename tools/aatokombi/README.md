# AAtoKombi · 中国版 PQ 0478 仪表转向提示

**适配 `MST2_CN_VW_PQ_P0478T`，包括本次核对的 PQ 配置搭配 ZR 0478 HMI 的车机。** 仅通过离线测试，尚未实车验证。适合机械仪表中间的小屏。Android Auto 可尝试显示方向、距离、路名和媒体信息。百度 CarLife 本版试验转向箭头和路名，暂不显示距离。两者均不含完整地图。实际页面和中文字体取决于车辆配置。

**CarLife 的数据能否送达、方向参数顺序和仪表渲染仍待实车确认。请在停车状态下测试，不要按实验提示驾驶。**

## 使用前

1. 先确认中控屏已能使用百度 CarLife 或 Android Auto 导航。测试 CarLife 无需先连接 Android Auto。插件不负责开通手机互联，也不处理 CarPlay。
2. 长按 MENU，打开 Service Mode → Software Update，核对完整版本串。仅凭末尾的 0478 不能确认适配。不要在这个页面刷入插件。
3. 停车并保持供电稳定。两种导航共用一个插件。即使只测 CarLife，启用也会替换 Android Auto 接收库并改动 HMI 启动脚本，有启动异常的风险。先保存可恢复的备份。已有其他仪表导航插件时，先按其原说明还原。若曾启用越野记录器，先停用并重启。

## 安装与验证

**公开 Actions 基础包只提供菜单、安装脚本和日志导出入口，不含 AAtoKombi 或 CarLife 插件。** 单独更新 Toolbox 不能启用仪表导航。请先按照[开发者复现](#开发者复现)在本地构建配套文件。

1. 把本地生成的 `MIBSTD2_Toolbox-PQ-P0478T-AAtoKombi.zip` 解压到空白 FAT32 SD 卡或车机可读的 U 盘根目录，直接看到 `cpu/`、`toolbox/` 和 `custom/`。建议用 SD 卡，紧急恢复只扫描 SD1 和 SD2。
2. 只插这一份 Toolbox 介质。已有 Toolbox 时在绿菜单打开 `MIBSTD2_Toolbox → Update_and_Uninstall → Update Toolbox from SD card or USB drive`。更新完成后重新进入绿菜单，确认欢迎页为 `v1.5.1-pq.5`。更新菜单不会安装或更新插件。若 pq.3 因 HMI 校验中止并显示 `No system files changed`，无需先卸载。已启用 pq.4 插件的车机无需重新启用。从更早版本升级插件时请重新执行第 4 步。功率记录器处于启用状态时，先停用并确认 `RESTORED`，再操作插件。
3. 可先用 `Customization → Navi → Dump files (stock libgal, HMI, DisplayManager, for building)` 留存原件。备份在介质的 `dump/<版本>/<序列号>/`，包含设备信息，请勿公开上传。
4. 在 `Customization → Navi` 选择 `Enable AAtoKombi`。介质上的 `custom/java/AAtoKombi.jar` 和 `custom/sal/PreparePQ.jar` 已配套。无需另放原厂升级包、SO 文件或其他版本的菜单。不要按返回、断电或拔卡。
5. `Matched HMI classes: PQ P0478T.` 和 `Matched HMI classes: ZR P0478T on PQ.` 都是正常提示，后者对应本次实车文件。看到 `Verified CN PQ P0478T HMI, AAtoKombi and GAL.` 表示配套检查通过。继续等到 `Completed. Please reboot the unit to apply changes.`，确认没有错误后完整重启车机。连接手机，在停车状态下启动一条导航路线，检查仪表导航页或媒体页。停止导航后检查提示能否消失。

若提示 `Aborted` 或文件不匹配，保留原文并停止。不要更名混装其他版本。Android Auto 路径依赖 1.7 导航消息。双导航开关与本插件是独立功能，测试时无需开启。

## CarLife 实车测试与导出日志

1. 完整重启后连接 CarLife，打开百度地图并开始导航，保持约 30–60 秒。可在停车状态下使用模拟导航，但模拟模式可能不发送转向事件。记下中控提示的方向、仪表当前页面和显示内容。若仪表没有导航页，切换至媒体页并选用 CarLife 音源。
2. 结束导航并等几秒，检查提示是否清除。断开手机。如果车机只有一个 USB 口，此时再插回 Toolbox 介质。
3. **在熄火或重启前**，进绿菜单 `Customization → Navi → Export CarLife navigation log`。看到 `Saved CarLife navigation log` 后取出介质。只需提供 `dump/carlife/<日期时间>.log`、手机系统、CarLife 版本和上述观察结果。不要上传完整的原车备份。

日志在车机内存盘 `/dev/shmem/carlife-nav.log`，达到 128 KiB 后从头写入，重启可能丢失。连接时约每 15 秒记录一次状态。仅记录时间、状态、数字参数和路名字符数，不保存实际路名、坐标、视频、联系人或车辆序列号。

| 日志内容 | 如何判断 |
| --- | --- |
| `attach`、`poll started` | CarLife 适配器加载，仪表轮询开始。两行出现顺序可不同 |
| `subscribe requested attr=7,9`、`videoAvailable=true valid=1` | 发出了转向和视频可用状态订阅请求。后者可用来确认同一监听器收到状态回调 |
| `connected=true owner=2` | 当前由手机导航。若持续 `callbacks=0`，插件没有收到转向回调 |
| `nextTurn valid=1 raw=… roadChars=…` | 收到有效标记和四个原始整数。暂按前两项为方向和动作解释，后两项仅用于核对。无效或无法解释的转向会被忽略 |
| `pqNav`、`pqMedia`、`mqbNav`、`mqbMedia` | 状态行标出实际加载的仪表接口。使用哪套接口由车机运行状态决定，不能只看 HMI 文件名 |
| `publish` | 插件尝试刷新导航页或媒体页，`mediaPending` 表示媒体接口尚未就绪。不能据此确认仪表实际显示。若见 `BAP failed`，保留该行和前后日志 |
| `drop`、`clear`、`unsubscribe` | 导航停止、连接结束或状态过期。超过 90 秒没有新转向时清除旧提示 |

如果出现 `No CarLife log in RAM`，核对版本、是否重新启用插件并完成重启，以及测试后是否又重启过。即使仪表没有变化，只要能导出日志就有排查价值。

## 停用和恢复

进入 `Customization → Navi → Disable AAtoKombi`，确认提示已还原接收库后完整重启。卸载 Toolbox 或升级车机固件前先停用。原库备份在车机的 `/tsd/lib/sal/gal/libext.google.gal.receiver.so.aatokombi.bak`。若提示恢复失败，保留备份和报错，不要继续覆盖。

如果装完无法进入绿菜单，可在另一张 FAT32 SD 卡根目录创建名为 `reset` 的空文件（无扩展名），插入 SD1 或 SD2 后重启。此恢复功能依赖启动脚本能运行。它会尝试停用多个 HMI 插件并还原启动脚本，会影响其他定制项。保留卡上的 `reset.log`。

## 验证范围与来源

pq.4 在安装时检查 J9 文件标识、插件覆盖的 19 个类及 8 个关键接口和依赖。检查使用两份原厂 JXE 的类位置和内容摘要，其他位置的修改不会因整份 HMI 的哈希变化而触发拒绝。移动类位置或修改相关类仍可能需要重新适配。保留 PQ 版本串、插件和 GAL 原库及重建结果校验。原生 ZR 版本串、其他 0478 和其他 GAL 版本不在本包支持范围内。安装程序只读 `MIBHMI.jxe`，不会将其还原为原厂 HMI。

本次使用中国版大众 PQ 导航固件 `3G0919360JM`、HMI `H29.319.93 STD2NavPQ_CHN`。CarLife 使用原厂 DSI 服务和独立监听器。测试用模拟回调驱动实际适配代码和原厂 PQ BAP 数据类，覆盖左右转、到达、中文路名、媒体页、清屏、重连和日志导出。另测了 Android Auto 导航解析、接收库逐字节重建、重复安装及卸载。未验证实车手机连接、仪表编码或渲染。

AAtoKombi 来自 [MrGame11/mib-std2-AAtoKombi](https://github.com/MrGame11/mib-std2-AAtoKombi/tree/1d36ae3171f11e0e8ad2f6572cbec94c212197c4)，基于 [kkrvch 的 Kombibridge](https://github.com/kkrvch/mib-std2-kombibridge) 和 [adi961 的 Android Auto 仪表项目](https://github.com/adi961/mib2-android-auto-vc)。本目录中的 AAtoKombi 适配代码及补丁沿用上游 [CC BY-NC 4.0](LICENSE.md)，仅供非商业使用。修改涉及 Java 内部类引用、异常声明、原厂常量、原车导航路名接口、CarLife 转向提示和国行固件打包。请保留本说明及许可文件。原厂固件和接收库不在此许可范围内。

## 开发者复现

Actions 运行 `python3 -B tools/aatokombi/build.py --ci`，使用 JDK 21 和 ksh 编译安装助手，通过模拟数据测试缺件退出、安装、还原和日志导出。随后 `python3 tools/offroad/package.py dist` 从已提交的 HEAD 制作基础包。即使本地存在两个 JAR，默认打包也不会读取它们。

重新构建上游插件时，使用上面指定的 AAtoKombi 源码和其构建环境（JDK 8、clang、lld、Python 3 和 pyelftools）。在 Linux 下把 JDK 8 放在 PATH，JAVA_HOME 指向仓库使用的 JDK 21。准备同一版固件的 `MIBHMI.jxe`、由其转换的 `MIBHMI.jar`、`classes.zip`（J9 Foundation 1.1）、`runHMI.sh` 和原厂 `libext.google.gal.receiver.so`，放在同一个本地目录。此处的 JXE 转换使用 [n0Live 的 jxe2jar](https://github.com/n0Live/mib-std2-kombibridge-pr/tree/07443def18ee023467c7d701268f1eaa74424ff4/tools/jxe2jar)。

```sh
python3 -B tools/aatokombi/build.py --source /path/to/mib-std2-AAtoKombi --firmware /path/to/pq-inputs --zr-hmi /path/to/zr-0478/MIBHMI.jxe
python3 -B tools/aatokombi/build.py --ci
python3 -B tools/offroad/package.py dist/local --with-aatokombi
```

本地构建使用国行 PQ 和 ZR 0478 的原厂 JXE 生成两组校验数据。整文件哈希仅在构建时核对参考样本。构建在临时目录应用 `P0478T.patch`，加入 `carlife/` 下的适配代码，运行上游构建和测试，核对 J9 Foundation API，并用车机原库重建结果与上游输出逐字节比较。若更换工具链导致产物变化，先复核本地输出再更新构建脚本中的差异数据摘要。安装助手只在校验 HMI、插件、原库及重建结果后才输出到内存盘。安装脚本随后备份原件并写入系统。

`--with-aatokombi` 会从本地 `tools/aatokombi/` 读取并核对 `AAtoKombi.jar` 和 `PreparePQ.jar`，其他文件来自 Git 的 HEAD。两个 JAR、含插件的安装包、固件输入和完整接收库都留在本地，请勿提交或上传到公开构建。
