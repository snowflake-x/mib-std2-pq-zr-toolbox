# PQ Climate · P0478T 实验版

仅供已装 MIB STD2 Toolbox 的 MST2_CN_VW_PQ_P0478T、HMI H29.319.93 测试。未在实车验证。会改启动脚本，若 HMI 无法启动，绿菜单也可能不可用。没有独立于 HMI 的恢复手段时请勿安装。不要与 Offroad Logger 同时启用。

## 绿色工程菜单

停车、保持供电稳定，先用 Toolbox 导出 HMI 和 Skins。将 `MIBSTD2_Toolbox-PQ-P0478T-Climate.zip` 解压到空白可写 FAT32 SD 卡根目录，确认有 `cpu/`、`toolbox/`、`custom/` 和 `PQClimate/`，预留至少 100 MB 备份空间。只插这一张卡。

已有 Toolbox 时，先备份自定义菜单和脚本，执行 `MIBSTD2_Toolbox → Update_and_Uninstall → Update Toolbox from SD card or USB drive`。重新打开绿菜单，进入 `Customization → HMI patches`。更新 Toolbox 本身不会自动安装或卸载空调。

| 选项 | 行为 |
| --- | --- |
| Install PQ Climate | 自动备份后安装，看到 `INSTALLED` 后完整重启。已安装时只显示状态。 |
| Uninstall PQ Climate | 还原安装前的文件，看到 `RESTORED` 后重启。未安装时不会执行安装。 |
| PQ Climate Status | 无需 SD 卡，只读检查启动脚本、插件、本地备份和 PQ 布局。显示 `NOT INSTALLED`、`INSTALLED (pq/zr)` 或 `INCOMPLETE`。安装状态不代表空调 ECU 已响应。 |

Actions 基础包只有入口和管理脚本。可将独立包中的 `PQClimate/` 单独复制到卡根目录补齐资源。安装后正常运行无需留卡。重启后等待 75 秒，检查主菜单图标、温度、风量和风向。控制器后续刷新可能隐藏图标。

## 备份与还原

安装前的启动脚本及被替换的图片库、索引保存在车机 `/tsd/hmi/.pq-climate/` 和 SD 卡 `backup/PQClimate/<时间>/`。卸载时插入原卡，PQ 模式会先将当前图片库和索引保存到 `removed-<时间>/`。使用 ZR 图片索引时只改菜单，原车图片不变。先卸载后来改过启动脚本的插件。

出现 `FAILED` 或 `INCOMPLETE` 时保留备份并检查提示。若提示还原未完成，重启前再次执行卸载。缺少原件时请保留 SD 卡备份用于独立恢复。不要强行覆盖未知图片索引。

## 独立 SD 卡

旧版 Toolbox 仍可将 `PQ-Climate-SD.zip` 解压到另一张空白卡根目录，使用 `Tools → Run toolbox.sh script`。首次运行安装，再次运行还原。独立脚本与绿菜单共用安装状态，已安装时不要用独立脚本查状态。

## 实际改动

原厂 PQ 索引下，安装器从车机读取原有 517 张图片，追加一套 0200000000 的 32 张空调图。17 个车型编号共用这些图及 3 个布局文件的副本。识别到原厂 ZR 索引时只安装菜单插件，继续用车机原有的 ZR 资源。其他索引不支持。

插件在正常启动后约 15、45、75 秒设置运行时图标标志并发布菜单显示属性 1610080 和 2110057，跳过原厂 SystemCommon 持久化写入。没有修改空调 ECU、BAP 或 CAR 上下文，也不会模拟空调数据。主菜单能否进入、是否有数据和能否触摸调节是三个独立的实车验证项。

换图时可对安装后导出的 skin0 按原有 MCF 流程操作，保持索引及图片数量一致。PQ 空调左舵座舱为 img_546.png，背景为 img_548.png。还原会恢复安装时的原车图片，安装后的改图请单独保存。
