# MIB STD2 PQ/ZR 工具箱

[English](README.md) · **简体中文** · [插件与电脑端工具](tools/) · [GitHub Actions](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox-cn/actions/workflows/build.yml)

MIB STD2 Toolbox 在车机的绿色工程菜单（GEM）中增加 `MIBSTD2_Toolbox` 入口。你可以查看主机信息、导出和备份文件、调整车辆菜单选项，也可以更换皮肤、开机画面和系统音效，或从备份恢复原有资源。

本项目基于 [olli991 的 Toolbox](https://github.com/olli991/mib-std2-pq-zr-toolbox)，提供英文和简体中文安装包，并为国行大众 PQ 平台增加了扩展功能。工具箱和各插件的适配范围有所不同。

## 适用机型

- **硬件**支持 TechniSat / Preh 的 MIB STD2 PQ 和 ZR 主机。Delphi MIB2 STD 和 Harman MIB2 HIGH 不兼容。
- **固件**可通过长按 **MENU**，进入 `Service Mode → Software Update` 查看。请核对主机标签、厂商和完整版本串（Train），例如 `MST2_CN_VW_PQ_P0478T`。仅凭末尾的 `0478` 无法判断兼容性。
- **绿菜单**需要在 5F 信息电子设备的匹配设置中启用开发者模式。进入 `Testmode → Green Engineering Menu` 后，左上角显示 GEM 版本。

**写入前请先备份，停车操作并保持供电稳定。** 写入中断或系统文件不兼容可能导致车机无法启动。

## 下载安装包

打开 [Build Toolbox SD package](https://github.com/snowflake-x/mib-std2-pq-zr-toolbox-cn/actions/workflows/build.yml)，点击 **Run workflow**，选择 `zh-CN`（简体中文）或 `en`（英文）。构建完成后从 **Artifacts** 下载产物，解开外层压缩包。里面的 `MIBSTD2_Toolbox-*.zip` 是工具箱安装包，旁边有同名的 `.sha256` 校验文件。请勿直接使用 GitHub 的源码压缩包制作安装卡。

每个安装包只包含一种菜单语言。更换语言时，用目标语言的安装包更新工具箱即可。推送和标签构建默认使用英文。**简体中文版的字形和行宽尚未实车验证**，建议保留英文包。

## 安装与更新

将安装包解压到空白、可写的 FAT32 SD 卡根目录。打开卡后应直接看到 `cpu/`、`toolbox/`、`custom/` 和 `metainfo2.txt`。建议至少留出 1 GB 空间存放备份。

### 首次安装

支持服务模式安装的双卡槽导航主机可按以下步骤操作。

1. 如果固件为 `01xx` 或 `02xx` 且 GEM 为 `3.x`，用卡内的 `toolbox/gem/cpu/` 整个目录替换卡根目录的 `cpu/`。GEM 为 `4.x` 或更高时跳过这一步。
2. 打开点火开关，插入 **SD1**。长按 **MENU**，进入 `Service Mode → Software Update`，确认安装项为 `MIBStd2_Online_Approval` 后再继续。
3. 安装完成后打开绿菜单，确认出现 `MIBSTD2_Toolbox`。

部分机型可能不支持 SD 卡首装，包括 `5C0035684F` 以及部分 `5F003587*` 和 `5QA035874*` 主机。[安装清单](metainfo2.txt) 中列出变体号也不能保证兼容。若主机不识别更新或提示不兼容，请停止操作，不要修改已签名的清单。单卡槽主机及其他安装方式请参阅[安装与故障排查（英文）](INSTALL.md)。

### 更新与卸载

更新会清理旧版工具箱菜单和脚本目录，请先备份自定义内容。无需卸载旧版。插卡后进入 `MIBSTD2_Toolbox → Update_and_Uninstall`，选择“从 SD 卡或 U 盘更新工具箱”。更新完成后重新打开绿菜单，核对欢迎页版本。

卸载只移除工具箱菜单和脚本。请先按需恢复已修改的文件、匹配项和插件，再在同一页面选择“卸载工具箱”。

## 文件与备份

| 卡上目录 | 用途 |
| --- | --- |
| `dump/` | 存放从车机导出的文件和诊断信息。常规的全部导出不含完整 eMMC 镜像 |
| `custom/` | 存放准备导入车机的修改版文件 |
| `backup/` | 存放原文件备份，通常按固件版本和主机序列号分目录保存。请勿用修改版覆盖 |

## 插件与电脑端工具

[插件目录](tools/) 汇总了各插件的兼容范围、构建方法、使用说明和恢复步骤。基础包中可见的菜单项不代表已经包含对应的插件文件。

| 目录 | 功能 |
| --- | --- |
| [原厂固件比对](tools/firmware-diff/) | 对比车机文件与原厂升级包的差异 |
| [越野记录器](tools/offroad/) | 记录车辆数据和功率监视器的显示值 |
| [AAtoKombi](tools/aatokombi/) | 在仪表上显示手机导航的转向提示 |
| [PQ 空调菜单](tools/climate/) | 为 PQ 主机适配空调界面，处于实验阶段 |
| [电脑端工具](tools/#电脑端工具) | 处理皮肤和启动画面，分析蓝牙媒体日志 |

## 本地构建

在 Git 仓库根目录使用 Python 3 执行以下任一命令。

```sh
python3 -B tools/offroad/package.py dist --lang zh-CN
python3 -B tools/offroad/package.py dist --lang en
```

打包脚本从 Git 的 `HEAD` 读取基础文件，应用本地[翻译词表](tools/offroad/locales/zh-CN.json)，校验新旧两套 GEM 清单，并将安装包和 SHA-256 校验文件写入 `dist/`。省略 `--lang` 时沿用原英文包名。完整测试流程见[构建工作流](.github/workflows/build.yml)。

## 许可

工具箱沿用 [MIT 许可证](LICENSE)。[AAtoKombi 适配代码和补丁](tools/aatokombi/) 沿用 [MrGame11 原项目](https://github.com/MrGame11/mib-std2-AAtoKombi) 的 [CC BY-NC 4.0](tools/aatokombi/LICENSE.md)，仅供非商业使用。
