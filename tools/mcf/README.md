# MCF 皮肤图片

使用 Python 3、pkg_resources 和 Pillow。脚本会检查并尝试安装 `image` 包。请在独立工作目录中准备 `images.mcf` 副本，可同时放入 `imageidmap.res`。

从工作目录用 Python 运行本目录的 `extract-mcf.py`，编辑 `Unsorted/` 中的图片，保持文件名和尺寸。再运行 `compress-mcf.py`，默认输出 `images_new.mcf`。两个脚本均可不带参数运行。
