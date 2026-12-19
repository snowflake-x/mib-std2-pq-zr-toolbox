# PQ 车机本地诊断

针对 `MST2_CN_VW_PQ_P0478T`。使用已安装的 MIB STD2 Toolbox 和一张可写 SD 卡。无需开启 Telnet、启用热点或安装 HMI 补丁。脚本只读取车机的本地设置、网络接口和已有系统日志，报告写入 SD 卡。

## 运行

1. 把本目录的 `toolbox.sh` 复制到 SD 卡根目录。若已有同名文件，先另存。保留 LF 换行。Toolbox 会运行找到的第一份同名脚本。
2. 停车接通点火开关，等车机启动完成，打开一次功率计数器。建议先用原厂 HMI 采集。
3. 在绿色工程菜单选择 `MIBSTD2 Toolbox → Tools → Run toolbox.sh script from the root of the Toolbox drive`。
4. 等待屏幕显示 `Saved`，查看卡上的 `dump/pq-diagnostics-日期-时间.txt`。分享时只需这份摘要，无需上传完整系统日志或持久化文件。

## 如何判断

| 报告项 | 含义 |
| --- | --- |
| `5F part`、`MU` | 车机日志记录的主机零件号和软件版本。 |
| `19 gateway: not queried` | 未向网关发起诊断。脚本仅提取日志中的 7N0 907 530 系列候选号码，无法确认后缀、网关软件版本或安装列表。 |
| `Sport HMI menu 252`、`BCMFA menu 210` | 绿色菜单对应的原始菜单值。不能用它们判断实时信号是否有效。 |
| `BCMFA BAP 428`、`BCMFA bus 429` | 车机端行车电脑功能及总线配置。项目中 429 的枚举包含 0 舒适、1 动力、2 信息娱乐、15 不可用。 |
| `wlan0 client`、`wlan1 AP` | 客户端与热点接口的 IPv4 地址。未列出接口不足以判断是否配备模块。 |
| `WLAN is detected via DSI but not coded!` | 系统检测到模块，但 WLAN 的编码和匹配条件没有全部满足。无法仅凭此信息确定是哪一项。 |
| `Country not supported for WLAN` | 日志记录了地区限制。需核对车机实际配置。 |
| `HighFrequent options / data` | 分别统计高频车辆数据功能状态和数据更新相关的日志行数。错误日志也可能包含同名字段。 |
| `Last logged temperature` | 日志中最后匹配的温度原文，单位码 0 为摄氏、1 为华氏。未验证当时的有效标志。 |

查看 J5 和本机日志时应分别判断。没有记录、计数为零或 `not found` 都可能源于日志级别、启动日志被覆盖或本机文件格式不同。当前工具不读取其他控制器的故障码，不写入编码，也不执行匹配或清码。
