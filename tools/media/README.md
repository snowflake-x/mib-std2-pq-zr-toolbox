# 蓝牙媒体分析

在仓库根目录执行。单曲回放只需 Python 3，输入为 Toolbox 日志片段和 UTF-8 LRC 歌词。按日志中的播放进度单位选择 `--unit ms` 或 `--unit s`。遇到切歌事件时回放结束。

```sh
python3 tools/media/bt-media-preview.py track.log tools/hmi/coast.lrc --unit ms
```

`python3 tools/media/emulate-media.py` 使用 Unicorn 对 P0478T 原厂媒体程序做封面字段测试。需要已解包的 PQ 媒体模块和 Unicorn，脚本会在 `.firmware-work/emulator-deps/` 查找依赖。播放界面预览见 [HMI 说明](../hmi/README.md)。
