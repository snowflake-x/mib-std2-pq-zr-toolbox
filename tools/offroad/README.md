# PQ 0478 功率监视器和越野仪表日志

功率监视器一直显示 0 kW 时，可以把车机收到的功率和界面拿到的值放在一起看。记录器把前者写入 `dynamic.csv`，后者写入 `model.csv`。它不改功率显示，也不收发原始 CAN 帧。

适用版本为 `MST2_CN_VW_PQ_P0478T`，包括使用 ZR 0478 HMI 的 PQ 车机。已用车机导出的 HMI 类库和两套原厂启动脚本做过离线测试，还没上车验证。

启用时会临时修改 `runHMI.sh`，有中控启动失败的风险。停车后操作，保持供电稳定。记录器只认 SD1 和 SD2，U 盘不能用。停用前不要安装、更新或卸载 AAtoKombi，两个插件都会改同一个启动脚本。

## 准备 SD 卡

用一张可写的 FAT32 卡。下面两种装法选一种，文件不要混放。

| 已有环境 | 怎么装 | 从哪里启动 |
| --- | --- | --- |
| 使用本分支 Toolbox | 把 `MIBSTD2_Toolbox-PQ-P0478T.zip` 解压到卡根目录，保留 `custom/java/PQOffroad.jar.gz`。建议留出 1 GB。已装旧版时先从 `Update_and_Uninstall` 更新，再重新打开绿菜单 | `Customization → HMI patches → Enable Offroad Logger` |
| 已装其他版本 Toolbox，只想录日志 | 把[独立脚本包](PQ-Offroad-P0478T.zip)里的 `toolbox.sh` 和 `PQOffroad.jar.gz` 放到卡根目录，留出 32 MB。不要解开 GZ | `Tools → Run toolbox.sh script from the root of the Toolbox drive` |

首次安装 Toolbox 先看项目 README。更新菜单不会自动开始记录。只插一张带记录器的卡，以免执行到另一份脚本。

## 开始和停止

1. 从上表对应的入口启动。看到 `ARMED` 后，留着 SD 卡，完整重启车机。记录器只在下一次正常启动时加载，最多等 120 秒找卡。
2. 先原地录 30–60 秒。转一下方向盘，看看越野仪表的转角是否变化，再切到功率监视器。换页面不影响采集。
3. 停车后选 `Disable Offroad Logger`。用独立脚本的，再运行一次 `toolbox.sh`。录满 15 分钟或 24 MiB 后会自动停写，但还得执行这一步还原启动脚本。
4. 看到 `RESTORED` 后重启，再正常弹出 SD 卡。每次记录都单独存到 `dump/offroad/<会话号>/`。

## 停车时查询录制状态

更新本分支的 Toolbox 后，在 `Customization → HMI_patches` 选择 `Offroad Logger Status`。每次点击只读一次当前会话，不会停止记录、修改启动文件或写卡。一般约 1–2 秒出结果，无数据时最多观察 12 秒。再次点击可刷新。

| 屏幕提示 | 含义 |
| --- | --- |
| `IDLE` / `ARMED` | 尚未启用 / 已准备好，留卡完整重启 |
| `NOT STARTED` / `STARTING` | 尚未开始写入或文件还未就绪。车机启动后最多等 120 秒找卡，再查一次 |
| `RECORDING` | 观察到当前会话的日志在增长。即使只有界面数据或状态计数在变化，也会显示此状态 |
| `NO PROGRESS` | 观察期间日志没有增长。保留卡再查询，持续无变化时停车停用并检查日志 |
| `SD MISSING` / `DUPLICATE` | 未找到会话对应的卡 / 两个卡槽出现相同会话 |
| `DONE` / `FAILED` | 已结束并显示统计 / 记录失败并显示异常。仍需执行停用还原 |

`DSI14` 对应车辆动态数据。`valid` 表示最近一帧有效，`invalid` 表示该帧无效，`no frames` 表示没读到完整帧，`old frame` 表示该帧比最新日志时间早了 10 秒以上。`Valid samples` 为累计有效帧数，约每 10 秒刷新。时长由车机日志时间估算，校时可能影响读数。

`Steering` 按原厂界面换算转角，`Oil` 是最近上报的油温，`Power` 和 `Abs` 是车辆服务上报的功率和绝对增压压力。缺值或无效时显示 `--`。有效帧中的 0 会保留，单凭这个数无法判断该车是否支持相应字段。

## 结束后看 DONE

`RESTORED` 只说明启动脚本已还原。要确认有没有录到，打开卡上的 `DONE`。`valid14` 大于 0，且 `Wheel changed` 为 `yes`，表示记录器收到了有效数据并且转角有变化。

`Nonzero power/boost` 分别统计功率和绝对压力非零的次数。`Nonzero max kW/boost` 统计两项上限非零的次数。`dropped` 是队列满时丢掉的回调数。

没有 `DONE` 时，先看有没有 `FAILED`。如果只有 `ARMED`，检查卡槽和启动情况。`RUNNING` 只标记开始写入，正常结束后也会保留。若提示 `Cancelled`，说明还没触发那次启动就停用了记录器。

## 日志文件

| 文件 | 内容 |
| --- | --- |
| `environment.txt` | 软件版本串、启动脚本版本、变体注释、PQ 和 ZR 模块号、`isPQVariant` 启动参数。没有读到的字段留空 |
| `dynamic.csv` | DSI 14 的全部 27 个字段。两个车速各拆成数值、状态、单位。重点对照 `wheelAngle`、`currentOutputPower`、`absChargingAirPressure`、两轴加速度、转速和扭矩 |
| `options.csv` | DSI 12、16 和仪表 4 中有关字段的 `state`、`reason`。选项状态 0 表示未提供，1 表示暂不可用，2 表示正常 |
| `limits.csv` | DSI 17 的最大功率、最大绝对压力、最大扭矩、排量、喷射类型 |
| `temperatures.csv` | 仪表 64 和 63 的油温、水温及状态和单位。温度本身的 `state=1` 表示有效 |
| `model.csv` | 约每 200 毫秒读取显示模型。含转角、海拔、罗盘角度、油水温、车速、功率、压力、G 值、量程及有效位。罗盘只读导航缓存，未就绪时留空 |
| `status.txt` | 绑定到的服务、空回调、异常及约每 10 秒的计数 |

按 `time_ms` 对齐两个 CSV。它用的是车机时钟，GPS 校时可能让时间跳变。`flag=1` 表示本次回调有效，`0` 表示未知，`2` 表示无效。空白表示缺值，别当成 0。HMI 可能仍保留默认值。

排查问题时可以提供 CSV、`environment.txt`、`status.txt` 和 `DONE` 或 `FAILED`。日志含时间、车速、转角、海拔和航向。`runHMI.before` 是自己的启动脚本备份，留在本地。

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

    classDef observe fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    class dsi,model,log observe
```

### 功率一直是 0 kW

停车后轻转方向盘。`dynamic.csv` 里的 `wheelAngle` 和 `model.csv` 里的 `steeringAngle` 应该都能看到变化。这版 HMI 会将前者按整数除以 15。按 `time_ms` 对齐两份日志，再看同一时刻的功率。

- `flag=1` 时，`currentOutputPower` 有变化，页面仍是 0。查 `model.csv` 的 `power`、`powerValid` 和 `maxPower`，再对照 `limits.csv` 的量程。压力异常时同样检查 `maxBoost` 和有效位。
- 转角在变，`currentOutputPower` 始终是 0。查 `options.csv` 中这个字段的 `state` 和 `reason`。
- 连 `flag=1` 的记录都没有。先看 `status.txt` 和 `DONE`，这次采样还判断不了功率。

记录器读不到原始 CAN 帧。单凭这几份 CSV，无法判断网关有没有转发某条报文。

## 启动改动与恢复

如果旧版提示 `Cannot save HMI details to SD. No changes.`，且已生成 `runHMI.before` 和空的 `environment.txt`，说明启用过程停在写入环境信息这一步。新版使用车机 ksh 内置的 `print`，写入后会读回核对。若提示 `Cannot write environment.txt` 或 `Cannot verify environment.txt`，先检查 SD 卡写保护、剩余空间和文件系统。未看到 `ARMED` 时无需为记录器重启。

pq.5 允许 PQ 和 ZR 模块信息并存，也不再按变体注释判断机型。能读到软件版本串时，必须是 `MST2_CN_VW_PQ_P0478T`。读不到时，脚本会查 `hmipq.info` 的 `4478045` 或 `hmizr.info` 的 `4478046`。两套启动脚本的版本都是 `H29.319.93`。

启用时，脚本把 `/tsd/hmi/runHMI.sh` 备份到 SD 卡的 `runHMI.before`，再短暂挂载系统分区为可写。原脚本、记录器 JAR 和独立的组件配置保存在 `/tsd/hmi/.pq-offroad/`。记录器占用 77 号，插在普通自启动列表末尾的 `StartupManager`（15 号）前面。77 号已占用、列表不唯一或末项不对，都会在写系统前退出。原始 JXE、全局组件配置和其他插件的 `.bak` 文件保持不变。

正常启动时，脚本先把 `/tsd/var/pq-offroad.armed` 改名为 `.used`，再加载记录器。如果这次中控没有正常起来，停车后再完整重启一次。标记已经消耗的情况下，第二次会走原来的启动流程。能进绿菜单后再停用记录器。若还原校验失败，保留报错和备份，不要继续覆盖启动文件。

## 本地构建

`python3 -B tools/offroad/build.py --ci` 需要 JDK 21 和 ksh。测试会模拟 DSI 回调、写卡、启用和还原，并把每个 class 与原厂类库环境下的编译结果逐字节比对。

改过 Java 或启动脚本后，运行 `python3 -B tools/offroad/build.py` 重新生成独立包，并同步两套 GEM 菜单和校验清单。构建会读取本地解包的 P0478T 模块，以及 `.firmware-work/hmi-lab/` 下的 `MIBHMI.jar` 和 `platform.jar`。使用 J9 Foundation 1.1 API，输出 class 版本 47。

`python3 -B tools/offroad/package.py dist` 从 Git 的 `HEAD` 生成 Actions 使用的基础包和 SHA-256 校验文件。基础包包含记录器。AAtoKombi 另见[本地编译](../aatokombi/README.md#本地编译)。
