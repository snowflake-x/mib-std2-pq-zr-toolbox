# 启动画面

使用 Python 3.10 或更新版本及 Pillow。在仓库根目录准备 `startup_x.boot` 副本，先解包，修改 `extracted/` 中的图片后再生成新文件。

```sh
python3 tools/startup/extract-startup_x.boot.py startup_x.boot extracted
python3 tools/startup/compress-startup_x.boot.py startup_x.boot startup_new.boot extracted
```
