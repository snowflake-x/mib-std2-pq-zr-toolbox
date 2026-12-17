# AAtoKombi 国行 PQ 0478 适配

适用版本为 `MST2_CN_VW_PQ_P0478T`，包括 PQ 车机装了 ZR 0478 HMI 的情况。长按 MENU，在 `Service Mode → Software Update` 看完整版本号。原生 ZR 车机不在这次适配范围内。

这个版本给机械仪表中间的小屏发转向提示，不投整张地图。Android Auto 走上游的 1.7 导航消息，可以发方向、距离和路名。CarLife 目前只试了箭头和路名，手机能否发出转向事件、四个参数的顺序、仪表能否显示中文，都还要实车确认。只做过离线测试，开车时请以原导航为准。

## 安装

从 Actions 下载的基础包有菜单，缺少插件。先按[本地编译](#本地编译)生成 `MIBSTD2_Toolbox-PQ-P0478T-AAtoKombi.zip`。解压后，卡上应当有这两个文件。

```text
custom/java/AAtoKombi.jar
custom/sal/PreparePQ.jar
```

手机互联要能正常用。只测 CarLife 也会修改 `runHMI.sh` 并替换 Android Auto 接收库。停车后备份，保持供电稳定。如果功率记录器还开着，先停用，看到 `RESTORED` 后重启。装过其他仪表导航插件的车机，先按原插件说明还原。

1. 将本地包解压到 FAT32 SD 卡或 U 盘根目录，只插这一份。建议用 SD 卡，紧急恢复只扫描 SD1 和 SD2。
2. 已装 Toolbox 的车机，进绿菜单选 `Update_and_Uninstall → Update Toolbox from SD card or USB drive`。重新打开绿菜单，核对版本号。更新菜单不会自动安装插件。
3. 在 `Customization → Navi` 选 `Dump files (stock libgal, HMI, DisplayManager, for building)` 备份原件。`dump/<版本>/<序列号>/` 里有设备信息，留在自己电脑上。
4. 在同一页选 `Enable AAtoKombi`。等待 `Completed. Please reboot the unit to apply changes.` 后完整重启。中间不要返回、拔卡或断电。

`Matched HMI classes: ZR P0478T on PQ.` 表示识别到了 ZR 的 HMI，属于正常情况。看到 `Aborted` 就停下来，保留报错。不要把其他版本的 SO 和这两个 JAR 混用。

如果 pq.3 安装时已提示 `No system files changed`，可以直接重试。pq.4 已装好的插件不用重装。两种导航共用这一个插件，不用另外打开双导航开关。

## CarLife 日志

停车后连接 CarLife，打开百度地图，开始一条路线。等 30–60 秒，记下中控提示转弯时仪表显示了什么。没有导航页的仪表可以看媒体页，音源选 CarLife。模拟导航有时不会发转向事件。

结束导航，等几秒看提示是否消失，再断开手机。只有一个 USB 口的车机，这时就可以插回 Toolbox U 盘。

**重启前导出日志。** 在 `Customization → Navi` 选 `Export CarLife navigation log`。看到 `Saved CarLife navigation log` 后，文件在 `dump/carlife/<日期时间>.log`。

原始日志在内存盘 `/dev/shmem/carlife-nav.log`，写到 128 KiB 后从头覆盖。连接期间大约每 15 秒记一次状态。路名只记字数，日志不含坐标和车辆序列号。

| 日志内容 | 如何判断 |
| --- | --- |
| `attach`、`poll started` | CarLife 适配器加载，仪表轮询开始。两行出现顺序可不同 |
| `subscribe requested attr=7,9`、`videoAvailable=true valid=1` | 发出了转向和视频可用状态订阅请求。后者可用来确认同一监听器收到状态回调 |
| `connected=true owner=2` | 当前由手机导航。若持续 `callbacks=0`，插件没有收到转向回调 |
| `nextTurn valid=1 raw=… roadChars=…` | 收到有效标记和四个原始整数。暂按前两项为方向和动作解释，后两项仅用于核对。无效或无法解释的转向会被忽略 |
| `pqNav`、`pqMedia`、`mqbNav`、`mqbMedia` | 状态行标出实际加载的仪表接口。使用哪套接口由车机运行状态决定，不能只看 HMI 文件名 |
| `publish` | 插件尝试刷新导航页或媒体页，`mediaPending` 表示媒体接口尚未就绪。不能据此确认仪表实际显示。若见 `BAP failed`，保留该行和前后日志 |
| `drop`、`clear`、`unsubscribe` | 导航停止、连接结束或状态过期。超过 90 秒没有新转向时清除旧提示 |

`No CarLife log in RAM` 表示内存盘里没找到日志。先检查插件是否启用、启用后是否完成重启。试完导航又重启过的，需要重新录一次。

## 停用和恢复

进入 `Customization → Navi → Disable AAtoKombi`，确认提示已还原接收库后完整重启。卸载 Toolbox 或升级车机固件前先停用。原库备份在车机的 `/tsd/lib/sal/gal/libext.google.gal.receiver.so.aatokombi.bak`。若提示恢复失败，保留备份和报错，不要继续覆盖。

如果装完无法进入绿菜单，可在另一张 FAT32 SD 卡根目录创建名为 `reset` 的空文件（无扩展名），插入 SD1 或 SD2 后重启。此恢复功能依赖启动脚本能运行。它会尝试停用多个 HMI 插件并还原启动脚本，会影响其他定制项。保留卡上的 `reset.log`。

## 兼容性

测试用的是国行 PQ 导航固件 `3G0919360JM` 和 PQ、ZR 两版 `H29.319.93`。从 pq.4 起，安装时只读 `MIBHMI.jxe`，按原厂文件中的位置核对插件覆盖的 19 个类和依赖的 8 个类。其他位置改过通常不影响安装。类的位置或内容变了，仍会报 `HMI does not match`。

安装助手在内存盘里用车机原库和差异数据生成接收库。原库、插件和生成结果都要通过校验。离线测试覆盖安装、重复启用、卸载、模拟转向、中文路名、媒体页、断线重连和日志导出。

## 来源和许可

AAtoKombi 来自 [MrGame11/mib-std2-AAtoKombi](https://github.com/MrGame11/mib-std2-AAtoKombi/tree/1d36ae3171f11e0e8ad2f6572cbec94c212197c4)，基于 [kkrvch 的 Kombibridge](https://github.com/kkrvch/mib-std2-kombibridge) 和 [adi961 的 Android Auto 仪表项目](https://github.com/adi961/mib2-android-auto-vc)。本目录中的 AAtoKombi 适配代码及补丁沿用上游 [CC BY-NC 4.0](LICENSE.md)，仅供非商业使用。修改涉及 Java 内部类引用、异常声明、原厂常量、原车导航路名接口、CarLife 转向提示和国行固件打包。请保留本说明及许可文件。原厂固件和接收库不在此许可范围内。

## 本地编译

在 Linux 下准备 JDK 8、JDK 21、ksh、clang、lld、Python 3 和 pyelftools。让 `PATH` 里的 `javac` 指向 JDK 8，`JAVA_HOME` 指向 JDK 21。用上面链接中的 AAtoKombi 仓库，构建脚本会取指定提交，在临时目录应用 `P0478T.patch` 和 `carlife/` 下的改动。

`--firmware` 指向原厂 PQ 0478 文件所在的目录。需要 `MIBHMI.jxe`、用 [jxe2jar](https://github.com/n0Live/mib-std2-kombibridge-pr/tree/07443def18ee023467c7d701268f1eaa74424ff4/tools/jxe2jar) 转出的 `MIBHMI.jar`、J9 Foundation 的 `classes.zip`、`runHMI.sh` 和 `libext.google.gal.receiver.so`。另外用 `--zr-hmi` 指定原厂 ZR 0478 的 `MIBHMI.jxe`。

```sh
python3 -B tools/aatokombi/build.py --source /path/to/mib-std2-AAtoKombi --firmware /path/to/pq-inputs --zr-hmi /path/to/zr-0478/MIBHMI.jxe
python3 -B tools/offroad/package.py dist/local --with-aatokombi
```

第一步核对两份原厂 JXE，运行上游测试，并将重建的接收库和上游输出逐字节比较。第二步从 `tools/aatokombi/` 读取两个 JAR，其余文件取自 Git 的 `HEAD`。固件、JAR 和带插件的 ZIP 只在本地使用。

Actions 用 `python3 -B tools/aatokombi/build.py --ci` 编译安装助手，拿模拟数据测试安装脚本。公开包只带菜单、脚本和说明。
