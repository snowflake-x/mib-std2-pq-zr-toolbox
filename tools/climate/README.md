# P0478T PQ 空调界面

## 准备固件

PQ 和 ZR 都有空调通信及弹窗接口。PQ 的 skin0 没有空调图片映射，ZR 有 736 条映射，对应 376 张不同图片。两套 HMI 分别有 0 和 13 个 climate.clm。插件保留 PQ 通信程序，只取默认大众座舱所需资源。

从已展开的两套升级包读取 HMI 和 J9。使用空的输出目录，保持 firmware 只读。已有解包文件时可直接修改下方路径。

```powershell
foreach ($v in 'PQ','ZR') {
    $dest = "dist/climate-stock/$v"
    New-Item -ItemType Directory -Path $dest | Out-Null
    Get-ChildItem "firmware/MST2_CN_VW_${v}_P0478T*/cpu" -Recurse -Filter '*.tar.gz' |
        Where-Object Name -Match '^cpu_(hmi|j9_)' |
        ForEach-Object { tar -xf $_.FullName -C $dest --exclude='*.so*' }
}
```

## 离线资源包

这是电脑端的离线合并工具。生成的 ZIP 只包含 skin0 图片、索引和空调布局，不能直接刷机。没有修改菜单、状态机、BAP、启动脚本或 HMI 主程序。实车能否打开页面、同步温度和控制空调还未验证。

## 保留自己的车图

在 Toolbox 的 Dump 菜单导出 Skins，保留完整备份。构建时用导出的 skin0 作为第一个参数。示例用解包后的原厂 PQ 目录演示，直接照用只会带入原厂图片。需要 Python 3.9 或更高版本及 Pillow。

```powershell
$pq = 'dist/climate-stock/PQ/tsd/tmp/hmi/Resources/skin0'
$zr = 'dist/climate-stock/ZR/tsd/tmp/hmi/Resources/skin0'
python tools/climate/build.py $pq $zr dist/climate-v1
```

输入要求是 PQ P0478T 原版索引和 517 张图的 MCF，允许已经换过图。若实车使用 ZR 或其他索引，工具会拒绝构建。请保留实车文件，不要拿原厂索引覆盖。生成器将 32 张图追加到末尾，原有图片编号保持不变。17 个 PQ 车型共用 ZR 的 0200000000 默认布局，车型适配和出风口位置仍需实车核对。

## 继续换图

在输出的 images.csv 里按车型编号或资源名查 PNG。将需要替换的图片从 Unsorted 复制到单独的改图目录，保留文件名、尺寸和模式。相同 PNG 对应的多个资源路径会一起变化。原车图和空调图可以分别更换。

| 文件 | 内容 |
| --- | --- |
| img_358.png | 默认车型的指南针车图 |
| img_503.png | 默认车型的音响座舱 |
| img_546.png | 空调左舵座舱 |
| img_547.png | 空调右舵座舱 |
| img_548.png | 空调背景，左右舵共用 |

每次从同一份 PQ 备份构建，改图目录累计保留所有需要的替换图。输出目录必须是新目录。

```powershell
python tools/climate/build.py $pq $zr dist/climate-v2 --pictures ./改图
```

不要单独通过 Copy Skins 安装生成的 images.mcf。该脚本不会同步 imageidmap.res 和 51 个布局文件。旧的 517 张图的 MCF 也不能单独覆盖合并后的图片库。

## 离线验证

```powershell
python -B tools/climate/check.py $pq $zr
```

测试使用两份原厂 skin0，核对 MCF 和索引往返一致性，再用实际图片测试已有改图的保留、二次换图和 ZIP 内容。测试只写临时目录。

下一步需要对照当前实车的 skin0、使用中的 skin 目录及 HMI 配置，确认空调页面入口和数据订阅条件。历史备份中存在 ZR 主程序，不能仅凭 PQ 版本串判断实车的图片索引。
