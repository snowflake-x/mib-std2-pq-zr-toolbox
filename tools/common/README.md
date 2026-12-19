# 共享路径模块

`firmware_paths.py` 仅依赖 Python 标准库，供构建和分析脚本导入。它从自身位置确定仓库根目录 `ROOT`、只读输入目录 `FIRMWARE` 和工作目录 `WORK`（仓库下的 `.firmware-work/`）。

入口脚本将 `tools/` 加入模块搜索路径后，通过 `from common.firmware_paths import FIRMWARE, WORK, output_path` 导入。创建输出前调用 `output_path(path)`，目标指向固件目录时会抛出 `ValueError`。
