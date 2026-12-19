# 在 Mac 上运行 P0478T 蓝牙播放页

同目录的 [extract-hmi.py](extract-hmi.py) 使用 lzokay 从原厂 IFS 提取 JXE，[convert-hmi-views.py](convert-hmi-views.py) 使用 jxe2jar 转换 skin3 视图。两者都将结果写到 `.firmware-work/hmi-lab/`。单独回放日志和歌词见[媒体工具](../media/README.md)。

从项目根目录执行。使用 mise 管理的 Zulu JDK 21。需要本机解包的 P0478T 固件和已转换的 `.firmware-work/hmi-lab/{platform,MIBHMI,views}.jar`，这些文件由 Git 忽略。

```sh
mise where java@zulu-21
python3 tools/hmi/start-hmi.py --bluetooth
```

缺少 JDK 时运行 `mise install java@zulu-21`。关闭窗口即可退出。

- 空格暂停或继续，左右方向键切歌，R 切换循环，S 切换随机。可以点击按钮或拖动进度条。
- 用 `python3 tools/hmi/start-hmi.py --bluetooth --cover "/路径/封面.jpg"` 测试第一首的 JPEG 或 PNG 封面。图片会复制到本地 runtime/input-cover。切到下一首应恢复音符占位图。
- 用 `python3 tools/hmi/start-hmi.py --preview` 无窗口运行页面、封面和 Swing 输入测试，输出 `.firmware-work/hmi-lab/runtime/bluetooth.png`。可加相同的 `--cover` 参数。导出画面使用固定时间和进度。

BluetoothView 加载固件中的 Mbam 页面，调用 initWidgets 和页面脚本。SkinCanvas 从 skin3 和原厂控件读取布局、图片、字体与文本，用 Java2D 绘制已适配的控件。控件可见性和部分布局由桌面端处理。BluetoothPlayer 提供模拟曲目、计时器和桌面弹出菜单。

仅运行蓝牙主页。未启动完整 QNX 系统，未连接手机，不输出音频，也不写入原厂升级包。此测试只能验证界面能够显示传入的封面，无法证明实车蓝牙服务会提供图片。

## 封面与动态歌词

```sh
python3 tools/hmi/start-hmi.py --bluetooth --demo
python3 tools/hmi/start-hmi.py --preview --demo --at 26
python3 tools/hmi/start-hmi.py --bluetooth --cover ~/Music/cover.jpg --lrc ~/Music/song.lrc \
  --title "曲名" --artist "歌手" --album "专辑" --duration 240 --at 0
```

演示包含两首带原创封面和歌词的模拟曲目。第三首没有素材，用于检查原厂占位图和信息区。点击封面或按 L 可隐藏和恢复歌词。暂停、快进与后退都使用同一播放位置。演示从第 26 秒开始，指定外部歌词时默认从头开始。时长和起点均以秒为单位。

外部素材应用于第一首。UTF-8 LRC 支持多时间标签和毫秒偏移，正 offset 提前显示。每行按时间戳高亮，长行缩小后仍放不下会省略。歌词绘制在桌面图层，封面由模拟的曲目数据交给 Mbam 封面脚本，Java2D 绘制对应图片。未接入在线搜图、搜词、手机或真实音频时钟。运行时副本位于忽略的 .firmware-work/hmi-lab/runtime 中。
