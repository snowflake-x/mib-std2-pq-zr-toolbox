# PQ 插件目录

| 目录 | 用途 | 使用方式 |
| --- | --- | --- |
| [climate](climate/README.md) | 移植 ZR 空调图片、布局并尝试显示 PQ 空调菜单 | [HMI patches 安装、卸载和查状态](climate/SD.md)，也支持独立 SD 卡 |
| [offroad](offroad/README.md) | 记录功率监视器与越野仪表数据 | Toolbox 菜单或独立 SD 卡包 |
| [firmware-diff](firmware-diff/README.md) | 比对车机文件与原厂固件 | Toolbox 菜单或独立 SD 卡包 |
| [aatokombi](aatokombi/README.md) | 把 Android Auto 导航提示发送到仪表 | 构建带仪表导航插件的 Toolbox |
| [aatokombi/carlife](aatokombi/carlife/README.md) | 将百度 CarLife 转向提示接入同一仪表插件 | 原生接收功能暂停实车使用，仅供台架验证 |

空调插件与 Offroad Logger 都会修改 `runHMI.sh`，测试其中一个之前先卸载另一个。独立 SD 包中的同名 `toolbox.sh` 不能混用。

## 电脑端工具

| 目录 | 用途 |
| --- | --- |
| [hmi](hmi/README.md) | 提取 HMI、转换视图、预览蓝牙播放界面 |
| [media](media/README.md) | 回放蓝牙日志与歌词、分析封面字段 |
| [common](common/README.md) | 共享固件路径和输出目录检查 |
| [mcf](mcf/) | 提取和重新打包皮肤图片库 `images.mcf` |
| [startup](startup/) | 解包和打包启动画面 `startup_x.boot` |
| [gimp](gimp/mib2image.py) | 用支持 Python 2 的 GIMP 打开 `.mib` 启动动画 |
| [shadow](shadow/generate_shadow.py) | 根据输入的密码在工作目录生成 `shadow` 文件 |

皮肤和启动画面的命令见[中文使用指南](../README.zh-CN.md#皮肤和启动画面)。
