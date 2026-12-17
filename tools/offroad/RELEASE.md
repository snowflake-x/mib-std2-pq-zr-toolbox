# v1.5.1-pq.5

功率记录器现在能识别装了 ZR 0478 HMI 的国行 PQ 车机。版本串仍需匹配 `MST2_CN_VW_PQ_P0478T`，启动脚本版本为 `H29.319.93`。改过组件顺序或缺少 PQ 变体注释，也可以启用。77 号已占用，或启动列表最后一项不是 `StartupManager` 时，脚本会退出。

`dump/offroad/<会话号>/environment.txt` 新增了 HMI 版本、模块号和 PQ 启动参数。日志数据格式不变。已用实车导出的 HMI 类库和两套原厂启动脚本做过离线测试，尚未实车验证。

## 下载

- `MIBSTD2_Toolbox-PQ-P0478T.zip` 是基础包，带功率记录器和固件比对工具。解压到空白 FAT32 SD 卡根目录，已装 Toolbox 的车机从 `Update_and_Uninstall → Update Toolbox from SD card or USB drive` 更新。首次安装先看项目 README。
- `PQ-Firmware-Diff.zip` 只做固件比对。把同版本原厂包解压到卡上的 `stock/`，保留 CPU 模块的 `.tar.gz`。在绿菜单里选 `Tools → Run toolbox.sh script from the root of the Toolbox drive`。结果在 `dump/firmware-diff/`。

## 录一次功率日志

停车后进 `Customization → HMI patches`，选 `Enable Offroad Logger`。看到 `ARMED` 后保留 SD 卡并完整重启。先原地录 30–60 秒，转一下方向盘。

录完选 `Disable Offroad Logger`。看到 `RESTORED` 后重启再退卡。即使录满 15 分钟或 24 MiB，也得停用一次才能还原 `runHMI.sh`。保留卡上的 `runHMI.before` 备份。停用前不要改动其他 HMI 插件。

## 仪表导航

公开包有 AAtoKombi 菜单，不带插件 JAR。需要 Android Auto 或 CarLife 转向提示的，按 `tools/aatokombi/README.md` 在本地编译。已装 pq.4 插件的车机不用重装。CarLife 暂不显示距离和地图，测试日志要在重启前导出。AAtoKombi 适配代码沿用上游 CC BY-NC 4.0，仅供非商业使用。
