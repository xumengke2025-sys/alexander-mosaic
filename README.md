# 亚历山大马赛克 · 好了歌

一部以《亚历山大马赛克》为舞台的 Blender 短片。画外人物和器物把影子投到残画与石板上。送葬、新君继位、骑像积雪、两军交锋和罗马鹰旗依次经过同一面墙，最后由展厅灯光照亮残画。

这个仓库收录《近景墙影》审片版的制作源码和剥落分区数据。该版在本地渲染并核验为 1920 × 1080、24 fps、76.5 秒，战阵镜头从左右两翼各调度六排枪兵，并由战象从画面左缘进入。当前处于审片与返修阶段。

## 下载工程与影片

在 [《近景墙影》发布页](https://github.com/xumengke2025-sys/alexander-mosaic/releases/tag/near-wall-review) 下载工程 ZIP 或 1080p 成片。工程包包含可编辑的《近景墙影》、用于重建该版的《侧廊投影》母工程、制作源码，以及本次使用的图像、动作、模型与音频素材。解压后，用 Blender 4.5.4 LTS 打开 `壁画铁影·好了歌（近景墙影）.blend`，在场景列表选择「总剪辑」查看完整时间轴。成片 MP4 可以直接播放。

## 制作入口

| 脚本 | 用途 |
| --- | --- |
| [近景墙影.py](制作/近景墙影.py) | 从《侧廊投影》母工程生成《近景墙影》工程并设置镜头。 |
| [两侧入阵.py](制作/两侧入阵.py) | 调度两翼、后排枪兵的走位与压枪时序，以及战象的入画路径。 |
| [石壁放映出片.py](制作/石壁放映出片.py) | 按母工程哈希组织样张、正片图像序列、战阵选段和封装核验。 |
| [运行.ps1](制作/运行.ps1) | 较早版本的素材准备、场景构建和审片入口。 |
| [decay_zones.json](assets/decay_zones.json) | 初版的六处马赛克剥落分区及其画幅坐标。 |

## 本地依赖

原制作环境使用 Windows、D 盘项目目录、Blender 4.5.4 LTS、Cycles OptiX、NumPy、Pillow、FFmpeg 和 FFprobe。重做石面配准还需要 OpenCV。PowerShell 启动脚本从 `MOSAIC_BLENDER_DIR` 读取 Blender 目录。令 `MOSAIC_FFMPEG_DIR` 指向同时包含 `ffmpeg.exe` 和 `ffprobe.exe` 的目录，或将二者加入 PATH。仓库中的制作脚本支持下列本地路径配置。

| 环境变量 | 本地路径 |
| --- | --- |
| `MOSAIC_BLENDER_DIR` | 包含 `blender.exe` 和 `4.5/python/bin/python.exe` 的目录。 |
| `MOSAIC_PYTHONPATH` | 可选的 Python 依赖目录，例如提供 Pillow 的目录。 |
| `MOSAIC_ROME_II_DATA` | 《全面战争：罗马 2》的 `data` 目录。 |
| `MOSAIC_PHARAOH_DATA` | 《全面战争：法老 王朝》的 `data` 目录。 |
| `MOSAIC_WORKSHOP_DIR` | Steam Workshop 中《全面战争：罗马 2》的内容目录。 |
| `MOSAIC_RELIEF_IMAGE` | 搭建初版石室所用的浮雕参考图，可用授权图像替换。 |
| `MOSAIC_OPTIX_DEVICE` | 可选的 OptiX GPU 名称片段。留空时选择可用的 OptiX GPU。 |

《近景墙影》构建读取工程包中的 `壁画铁影·好了歌（侧廊投影）.blend`。出片时令 `MOSAIC_EDITION=近景墙影`，`MOSAIC_MODE` 可设为 `battle`、`stills`、`full` 或 `encode`。各生成进程的 `TEMP`、`TMP` 和 `TMPDIR` 指向项目下的 `_render-temp/tmp`，图像序列、预览与日志也写入 `_render-temp/`。其他早期版本的脚本可能还需要各自的阶段母工程。

## 素材来源与发布范围

影片使用了《亚历山大马赛克》的图像、《全面战争：罗马 2》《全面战争：法老 王朝》及 Steam Workshop 的模型和动作，以及陈知、游园惊梦《梦红楼》的录音。模型和动作的包名及条目见工程包内各素材目录的 `来源.json`。石室浮雕参考图来自克利夫兰艺术博物馆，藏品编号 1928.856.a，CC0。[馆藏记录](https://www.clevelandart.org/art/1928.856.a)
