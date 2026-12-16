## PQ 原厂固件比对 · 实验版

本次新增只读比对工具，已用 **MST2_CN_VW_PQ_P0478T** 离线测试，尚未实车验证。两个附件均不含原厂升级包。请自行准备与车机完整版本号一致的可信原厂包。每个 ZIP 都附有 SHA-256 校验文件。

- **PQ-Firmware-Diff.zip** 适合已经安装原版 Toolbox 的用户。解压到空白可写 FAT32 SD 卡根目录，保留卡内的 `toolbox.sh`。在绿菜单下打开 `Tools → Run toolbox.sh script from the root of the Toolbox drive`。无需更新 Toolbox。
- **MIBSTD2_Toolbox-PQ-P0478T.zip** 是完整 Toolbox。已有 Toolbox 可从 `Update_and_Uninstall → Update Toolbox from SD card or USB drive` 更新。重新打开绿菜单后选择 `Tools → Firmware_compare → Compare drivers and JARs`。

运行前将原厂升级包的外层解压到同一张卡的 `stock/` 目录，确保有 `stock/metainfo2.txt` 和 `stock/cpu/`，保留模块的 `.tar.gz`。比对过程不刷机、不改启动脚本，无需重启。完成后查看 `dump/firmware-diff/<日期时间-序号>/summary.txt`、`changes.txt` 和 `files.tsv`。工具核对 CPU 压缩包分块校验值，未验证原厂签名。详见[比对工具说明](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox/blob/v1.5.1-pq.1/tools/firmware-diff/README.md)。

## 完整版保留 PQ 越野仪表与功率监视器记录器

仅适用于 **MST2_CN_VW_PQ_P0478T**。下载附件 **MIBSTD2_Toolbox-PQ-P0478T.zip**，将内容解压到空白可写 FAT32 SD 卡根目录。GitHub 自动生成的 Source code 压缩包不适合作为安装卡。

- 已装 Toolbox 时，先用 `Update_and_Uninstall → Update Toolbox from SD card or USB drive` 更新并重新打开绿色菜单。首次安装请先核对项目 README 中的主机兼容性及安装要求。
- 停车并保持稳定供电。在 `Customization → HMI patches` 中选择 `Enable Offroad Logger`。出现 `ARMED` 后保留 SD 卡并完整重启车机。建议先原地测试 30–60 秒。
- 自动记录约 15 分钟，或达到约 24 MiB 时停止。停车后选择 `Disable Offroad Logger`，出现 `RESTORED` 后再重启。超时后仍需执行停用。数据保存在卡内 `dump/offroad/`。
- 日志包括方向盘转角、油水温、功率、增压、加速度、量程、有效标志及显示模型，包含车速和时间等行驶信息。记录器用于诊断，未修复功率监视器零值问题。

**仅通过离线测试，尚未实车验证。** 启用记录器会暂时修改 `runHMI.sh`。一次性启动标记消耗后再次开机会跳过记录器，启动脚本损坏时仍可能黑屏。请保留 `runHMI.before` 备份。详细说明见包内 `tools/offroad/README.md`。
