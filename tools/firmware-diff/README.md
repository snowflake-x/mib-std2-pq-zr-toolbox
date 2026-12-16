# 与原厂升级包比对驱动和 JAR

在已安装 Toolbox 的车机上单独运行。只读取车机文件，不改启动脚本，不重新挂载系统分区，不需要重启。报告写回同一张 SD 卡。已在电脑上用 MST2_CN_VW_PQ_P0478T 做离线测试，尚未在实机运行。其他版本须有相同的升级包布局和 J9 Foundation 环境。

## SD 卡怎么放

1. 使用一张可写的 FAT32 卡。若用的是原版 Toolbox，把独立包 PQ-Firmware-Diff.zip 解压到卡根目录。卡上若已有别的 toolbox.sh，请先另存或换一张卡。使用已集成此功能的 Toolbox 安装卡时可省略独立包。
2. 在卡根目录新建 stock 文件夹，把与车机完整 Train 一致的原厂升级包解压进去。只解开外层 7z 或 ZIP，保留 cpu 下面各模块的 .tar.gz。不要多套版本目录，不要把原厂 metainfo2.txt 放在卡根目录。可直接复制解包后的 metainfo2.txt 和整个 cpu 文件夹。已经带 stock 的本地比对包可跳过这一步。
3. 停车后插入 SD1 或 SD2，保持供电。只保留一张含 stock 的卡。独立版也请确保只有这一张卡带 toolbox.sh。

    SD/
      toolbox.sh                     独立版入口
      toolbox/utils/FirmwareDiff.jar
      stock/metainfo2.txt
      stock/cpu/media/20/default/cpu_media_20_default.tar.gz
      stock/cpu/...                  其余 CPU 模块保留原目录

## 运行

- 已装原版 Toolbox 时，进入绿菜单 MIBSTD2_Toolbox → Tools → Run toolbox.sh script from the root of the Toolbox drive。
- 已更新到带此功能的版本时，进入 Tools → Firmware_compare → Compare drivers and JARs。
- 这个工具无需进入 Software Update。读取升级包和比对可能需要几分钟。屏幕显示进度、前 8 条差异和汇总。等到脚本结束后再取卡。

## 看报告

每次在 dump/firmware-diff/日期时间-序号/ 下新建报告。先打开 summary.txt，确认结果为 DONE 或 PARTIAL。没有 summary.txt 表示本次未完成，不要采用中间结果。若提示 FAILED，检查 errors.txt、卡的写保护、车机版本和 stock 目录层级。

- changes.txt 只列差异与待检查项。
- files.tsv 按路径列出全部记录、原厂 SHA-1 和车机 SHA-1，可以用表格软件按制表符分列。
- MODIFIED 表示同路径内容不同，即使文件大小相同也能发现。ADDED 表示仅在车机存在。MISSING 表示车机路径缺失。SAME 表示内容一致。
- UNREADABLE 和 LINK 表示无法读取、读取中发生变化或文件与链接类型不一致，汇总标记 PARTIAL。未完成检查的项目不能当作正常或已修改。
- 文件差异本身不能证明是哪个插件改的。原厂版本、配置、已有备份和 Toolbox 自身更新都可能造成差异。

## 覆盖范围

比对原厂 CPU 模块中的可访问普通文件，包含系统及 /tsd/bin 下的程序、驱动、动态库、JAR、HMI 启动脚本、bundles.properties、视图包和 IFS/JXE 镜像。按原厂启动流程把 tsd/tmp/hmi 和 tsd/tmp/j9 映射为 /tsd/hmi 和 /j9。在 bin、sbin、usr/bin、usr/sbin、lib、usr/lib、tsd/bin、tsd/lib、tsd/hmi、j9、fw 和 tsd/dsp 下查找新增项目。会扫描 .pq-offroad 的 JAR。

IFS 等镜像按整个文件比较，不定位镜像内的单个类。跳过原厂符号链接的目标解析，不核对权限、运行内存、启动分区、独立控制器固件或第二节点。工具按 metainfo2.txt 对 CPU 压缩包做分块 SHA-1 校验，未验证原厂签名。请使用可信来源、适配本机的完整包。不会把升级包里的代码加载进车机。

## 构建与测试

在仓库根目录使用 JDK 21 和 ksh。python3 -B tools/firmware-diff/build_diff.py 使用本地原厂 J9 类库编译、运行模拟测试并同步两套 GEM 菜单和 hashes.txt。加 --ci --output dist 可在没有原厂固件时校验已打包的类并生成独立包。独立包不含原厂固件。
