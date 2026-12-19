# P0478T 功率计数器订阅测试

仅适用于 `MST2_CN_VW_PQ_P0478T` 原厂 HMI。已做静态分析和离线校验，未验证车机启动、7N0 网关转发或实车读数。目标车辆为国产六代 GTI，发动机为 EA888 二代。

## 这次能验证什么

原厂 `ASLTargetSportHmi` 先订阅 `DSICarVehicleStates` 的属性 12，读取各项功能状态。满足条件后再订阅属性 14（高频实时数据）和 17（量程等数据）。这里的“可用”指订阅判断中的状态非零，读数是否有效由另外的逻辑决定。

| 收到的非零状态 | 原厂订阅 | 测试版订阅 |
| --- | --- | --- |
| 仅增压，或增压加单轴加速度 | 否 | 是 |
| 仅横向和纵向加速度 | 否 | 是 |
| 有功率，其他任意 | 是 | 是 |
| 增压和两轴加速度 | 是 | 是 |
| 全部为零，或只有单轴加速度 | 否 | 否 |

增压表读取 `absChargingAirPressure`（绝对压力）。功率读取 `currentOutputPower`。G 表要求两轴状态均为 2 才标记有效，数值计算还检查点火和车速。停车时 G 表不动不能判断订阅是否成功。补丁保留这些判断，不把缺失值替换成零。

水温和油温分别来自 `DSICarKombi` 的属性 63 和 64。原厂 `ASLCarBordComputerHsmTarget` 只在温度状态为 1 且摄氏读数在对应区间内时将其标记为有效。水温为 50–130 °C，油温为 50–150 °C。此次未修改这条链路。

## 先核对车机

1. 用 Toolbox 的 `Dump → HMI` 导出当前镜像。保留独立副本。升级包不能反映车机上已有的其他改动。
2. 在电脑上执行下列命令，替换尖括号内的目录。省略输出路径时只校验，不生成文件。

```powershell
python tools/patch-pq-sport-hmi.py "dump/<train>/<serial>/hmi/tsd.mibstd2.hmi.ifs"
```

3. 只有原厂 SHA-256 匹配时才能生成测试镜像。工具拒绝覆盖已有文件。

```powershell
python tools/patch-pq-sport-hmi.py "dump/<train>/<serial>/hmi/tsd.mibstd2.hmi.ifs" "custom/hmi/tsd.mibstd2.hmi.ifs"
```

| 镜像 | SHA-256 |
| --- | --- |
| 原厂 | `47bb431eccc2e4c67f08006b555b6f82acae18931acf38748c33770faa671685` |
| 测试版 | `04855636afcb52e83486f8f58a074189ecafd0ec394dc99bad2192a67a3729ab` |

## 实车验证与恢复

**先确认有独立于 HMI 的恢复途径。** 镜像异常可能导致界面无法启动，届时也可能无法进入绿色工程菜单。Toolbox 的自动备份会跳过同名旧备份。测试前核对备份来源，并按项目提示保持稳定供电。

现有入口为 `Customization → Advanced → Copy HMI to unit`，从 SD 卡的 `custom/hmi/tsd.mibstd2.hmi.ifs` 复制。界面可用时，原菜单的 `Restore HMI from backup` 可恢复已核实的备份。脚本本身只在电脑上生成文件。

在同一辆车上比较原厂和测试版，记录暖机后停车怠速时油温、水温、增压和功率分别显示数字还是 `---`。如有 DSI 日志，请保留以下片段即可，删除 VIN 和序列号。

- `DynamicVehicleInfoHighFrequentViewOptions` 中绝对增压、功率、纵向及横向加速度各自的 `state` 和 `reason`。
- `DynamicVehicleInfoHighFrequent` 的实际数值及时间戳，尤其是绝对压力和相对压力。只有相对压力时，不能直接把它当成绝对压力。
- `BCViewOptions`、`BCCoolantTemperature` 和 `BCOilTemperatureValue` 的状态、数值及单位。

若原厂已经订阅，或四项状态全为零，测试版不会改变订阅结果。此时应优先查车辆数据提供端。普通日志缺少上述事件也可能是跟踪未启用，无法据此断定网关不转发。

## 补丁定位

在 `MIBHMI-STD-H29.319.93` 的 `rom.classes` 中，方法 `dsiCarVehicleStatesUpdateDynamicVehicleInfoHighFrequentViewOptions` 的指令偏移 215 对应文件偏移 `0x13D6BA3`。原指令 `99 36 00` 在增压不可用时跳到 269（检查取消订阅）。改为 `9A 0D 00` 后，增压可用时跳到 228（检查建立订阅），否则继续判断两轴加速度。功率分支保持原样。

该版本的两个指令字节及校验字段都在 LZO 字面量中。生成器用已验证的固定偏移修改镜像，同时更新 `rom.classes` 两处 ZIP CRC、解压后 imagefs 校验和及外层 IFS 校验和。偏移和预计算值只适用于上表的原始镜像。
