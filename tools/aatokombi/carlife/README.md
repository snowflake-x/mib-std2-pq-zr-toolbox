# CarLife 仪表导航

**原生 CarLife 暂停实车使用。** 连续转向测试曾导致互联服务崩溃和车机重启。当前版本尚未确认修复，后续验证请使用可恢复的台架。

`NavigationHandler.java` 对接 CarLife 导航事件，`CarLifeReceiver.java` 从共享内存读取原生接收层写入的提示，`CarLifeNav.java` 负责仪表输出。上级目录的 `build.py` 将这些 Java 文件编入 `AAtoKombi.jar`。原生接收层、日志导出和还原步骤见 [AAtoKombi 说明](../README.md)。
