# 琼华宫 · 体素三维 GIS

把 `E:\mcbuild\ImperialGarden` 的 **Qionghua45（Java 1.21.4）** 全图以原始体素分辨率转换为 **OGC 3D Tiles 1.1**，并配一套可直接使用的 **CesiumJS 三维 GIS 查看器**。没有降采样，楼梯、半砖、活板门、栅栏、墙、十字花草、灯笼等异形方块按原版 1.21.4 方块模型烘焙；整座园林 912 × 912 × 320 格一次性转完。

> 只读使用 `E:\mcbuild` 与 `E:\.minecraft`，未改动原工程、存档或游戏资源。
>
> **在线地图：<https://prqingyu.github.io/qionghua-gis/>**（3D Cesium，GitHub Pages，静态站点内容在公开仓库的 `gh-pages` 分支；首次加载约 579 MiB）。**Qionghua45 二维图志：<https://prqingyu.github.io/qionghua-atlas/>**（已同步到第 45 版总图）。
>
> **单色园林设计图（署名 Prqingyu）**：L-01 总平面（Qionghua45，A1 横幅，1:2000，叠加 5 m 等高线，水上栈桥采样已修订）：[打印 PDF](drawings/Prqingyu_琼华宫45_单色园林设计图.pdf) · [预览 PNG](drawings/Prqingyu_琼华宫45_单色园林设计图.png)；L-02 四处主建筑屋顶层与主层平面（1:500）：[打印 PDF](drawings/Prqingyu_琼华宫45_主建筑屋顶层与主层平面.pdf) · [预览 PNG](drawings/Prqingyu_琼华宫45_主建筑屋顶层与主层平面.png)。说明见 [drawings/README.md](drawings/README.md)。
>
> GitHub：公开代码与文档仓库 [Prqingyu/qionghua-gis](https://github.com/Prqingyu/qionghua-gis)；含 225 片 GLB、图集与 ArcGIS 文件地理数据库的**完整私有包** [Prqingyu/qionghua-gis-full](https://github.com/Prqingyu/qionghua-gis-full)（私有）。贴图来自 Mojang 客户端；公开 `main` 分支不放贴图，在线地图所需的 Cesium 运行资产（225 片 GLB、`data/atlas.png`、查看器）位于公开 `gh-pages` 分支，ArcScene GDB 等仍在私有仓库。

## 在 ArcScene 10.8 里浏览（本机 ArcGIS Desktop 10.8）

ArcScene 10.8 不能读 3D Tiles / glTF，另外做了一份 ArcGIS 原生兼容包：[`arcgis/Qionghua_ArcScene10.8.gdb`](arcgis/Qionghua_ArcScene10.8.gdb) 里有 25 个 MultiPatch 要素类（`zone00_00`…`zone04_04`，5×5 分区、每区 192×192 格、全图仍是 8,686,916 个三角，没有降采样几何），坐标系统一为 `WGS_1984_UTM_Zone_50N`（EPSG:32650，X 加 500000、Y 加 4400000）。在 ArcScene 里用 `Add Data` 直接选一个区即可（不要用 `.lyr`，本版已删除不可用的 2D 图层文件），建议从 `zone01_02`（琼华宫/天枢阁，76.6 万三角）或 `zone02_02`（承天门/太仪殿，74.0 万三角）开始；32 位 ArcScene 一次只加一个区。分区图、选择建议、贴图烘焙差异、校验与重建命令见 [`arcgis/README.md`](arcgis/README.md)；修复后的嵌入 ArcScene 引擎实测图见 [`reports/shots/arcscene_embedded_zone01_02.png`](reports/shots/arcscene_embedded_zone01_02.png)。

> 说明：ArcScene GDB 仍是 Qionghua29 的离线兼容包（8,686,916 三角）；本次更新的是在线 Cesium 三维站点、Qionghua45 GLB 瓦片、查看器和 83 处建筑索引。

## 打开查看

双击 [`start-viewer.cmd`](start-viewer.cmd)（等价于在本目录执行 `node tools/serve.mjs --open`），或直接访问已在运行的服务：

**http://127.0.0.1:5173/viewer/index.html**

需要支持 WebGL2 的 Edge / Chrome。建议独立显卡；在本机 RTX 5080 Laptop 16 GB 上实测见 [reports/实测报告.md](reports/实测报告.md)。查看器支持：左键拖动旋转、滚轮缩放、右键推拉、中键倾斜；`H` 回总览、`B` 开关建筑索引、`G` 开关米制参考网格。建筑索引列出 83 处建筑，点选后镜头飞往对应位置并显示场景标牌。工具栏的“总平面 L-01”“主建筑 L-02”直接打开本次的两张单色图纸 PDF。

![总览](reports/shots/overview.png)

## 存档自动同步

本目录的 `automation\sync_latest.py` 会在 `E:\mcbuild\ImperialGarden` 出现新的完整 Qionghua 快照时，一次重建三套成果：单色设计图 L-01/L-02、互动二维图志源码资产、Cesium 三维站点的 GLB/图集/建筑索引/查看器，并把三个发布分支同步到 GitHub。Windows 计划任务 **Qionghua Auto Sync** 每 5 分钟检查一次；本版 `Qionghua45` 于 2026-12-28 首次跑通。无新版本会直接跳过，失败不会推进版本号，下一轮自动重试。运行状态、日志、手动命令与方法见 [`automation/README.md`](automation/README.md)。

## 交付清单

| 路径 | 内容 |
|---|---|
| [`viewer/index.html`](viewer/index.html) | 交互式 CesiumJS 查看器（本地离线资源，含深色像素方块风 HUD、建筑索引、参考网格） |
| [`tileset.json`](tileset.json) | OGC 3D Tiles 1.1 tileset，根节点带 ENU→ECEF `transform`、虚拟锚点与统计元数据 |
| `tiles/t00_00.glb` … `tiles/t14_14.glb` | 225 片 glTF 2.0 二进制瓦片，合计 607,566,708 字节（579.4 MiB） |
| [`data/atlas.png`](data/atlas.png) | 2048 × 2048 RGBA 贴图集（129 张原版 1.21.4 方块贴图，4 倍最近邻放大 + 32 px 复制边） |
| [`data/compiled_quads.pkl`](data/compiled_quads.pkl) | 254 个调色板块状态的烘焙四边形（可复现网格的中间件） |
| [`data/world_meta.json`](data/world_meta.json) | 从工程 audit 提取的调色板、83 处建筑索引与坐标 |
| [`data/georef.json`](data/georef.json) | 虚拟锚点、椭球与名义比例 |
| [`exports/qionghua_buildings.geojson`](exports/qionghua_buildings.geojson) | 83 处建筑的 WGS84 点要素（含 MC/本地坐标、尺寸、层数），可直接进 QGIS / ArcGIS |
| [`exports/qionghua_palette.csv`](exports/qionghua_palette.csv) | 255 个调色板条目：状态字符串、渲染类别、体素计数 |
| [`reports/实测报告.md`](reports/实测报告.md) | 数据规模、网格结果、浏览器实测与限制 |
| [`reports/shots/`](reports/shots) | Qionghua45 实测截图：`qionghua45-overview.png`（总览）、`qionghua45-index.png`（83 处索引与 45 西上院）、`qionghua45-online.png`（线上验证） |
| [`arcgis/Qionghua_ArcScene10.8.gdb`](arcgis/Qionghua_ArcScene10.8.gdb) | ArcScene 10.8 用 MultiPatch 文件地理数据库：25 个分区要素类，437.0 MB（416.8 MiB，含 1024² 贴图） |
| [`arcgis/README.md`](arcgis/README.md) | ArcScene 加载步骤、分区索引、坐标公式、渲染修复记录与保真差异 |
| [`arcgis/zones_guide.png`](arcgis/zones_guide.png) · [`arcgis/zones_index.csv`](arcgis/zones_index.csv) | 5×5 分区图与各区三角数、坐标范围、建筑名单 |
| [`arcgis/zones_check.json`](arcgis/zones_check.json) | ArcPy 逐区回读校验记录（不再附带无法显示纹理的 `.lyr`；用 Add Data 直接加 GDB 要素类） |
| `pipeline/` | 可重跑的三维转换管线（见下） |

## 实测结果（本机最终产物）

| 项目 | 数值 |
|---|---:|
| 源数组（y, z, x） | 260 × 912 × 912 = 216,253,440 格位 |
| 非空气方块（site45.npy） | 38,669,797（14.53%） |
| 调色板 | 255 条（含空气）/ 254 种非空气方块状态 / 138 种基础方块 |
| 体素类别 | 不透明整方块 36,404,044；水 1,175,882；树叶 901,610；异形/薄型方块 134,339；玻璃 37,207；小装饰 16,715 |
| 输出瓦片 | 225 片（15 × 15，每片 64 × 64 格，边缘 16 格），全部非空 |
| 四边形 / 三角形 | 5,273,979 / 10,547,958 |
| 四边形分层 | 不透明 4,014,445；镂空 931,574；玻璃 45,984；水 281,976 |
| GLB 几何总量 | 607,566,708 B（579.4 MiB）；单片 64 KB – 11.2 MB，平均 2.70 MB |
| 顶点格式 | 位置 float32×3 + 图集 UV float32×2 + 线性顶点色 uint8×4 = 24 B/顶点，4 顶点/面 + uint32 索引；无逐顶点法线（`KHR_materials_unlit` 固定方向着色烘进顶点色） |
| 查看器运行内存（CesiumJS 统计） | 629,219,281 B（600.1 MiB；本机无头载入 Qionghua45，225 片全部载入） |
| 浏览器实测 | Edge 无头，ANGLE D3D11，RTX 5080 Laptop 16 GB：Qionghua45 本地首轮载入 9.16 s（三.js/纹理缓存冷，225/225 瓦片，无 pageerror） |

## 转换方法

1. **数据源**：`E:\mcbuild\ImperialGarden\.local\site45.npy`（uint8 调色板索引）+ `outputs/Tianque45/audit.json` 的 267 条 palette。它是安装脚本写入 `Qionghua45` 存档的同一份数据，生成时逐 section 回读校验过。
2. **方块模型烘焙**（[`pipeline/mcassets.py`](pipeline/mcassets.py)）：从本机 1.21.4 客户端 jar 只读解析 `blockstates/*.json` 与 `models/block/*.json`，处理 variants / multipart、父模型继承、纹理变量、元素旋转、x/y 变体旋转、UV 旋转与默认 UV。254 个状态全部烘焙成功，0 缺失模型、0 缺失贴图。输出 2,832 条状态级四边形（含楼梯的直/内/外转角、半砖、栅栏、墙、活板门、十字植物、灯笼、锁链等真实形状）。
3. **贴图图集**（[`pipeline/build_atlas.py`](pipeline/build_atlas.py)）：129 张原版贴图取 16 px 首帧（灯笼、海晶灯按 mcmeta 动画取首帧），放大 4 倍到 64 px，放在 128 px 单元内、四周复制 32 px 边，避免远景 mipmap 在图集瓦片之间串色（首版 4 px 边会造成远景发白，已修正并复测）。矮草、蕨、睡莲、橡树叶按平原草/叶色烘焙，云杉叶按针叶林暗绿色；已经带色的樱花叶、杜鹃叶、竹叶等不重复染色。
4. **体素网格化**（[`pipeline/build_tiles.py`](pipeline/build_tiles.py)）：NumPy 按状态分组，逐瓦片做邻居查询与遮挡剔除。不透明整方块只保留朝空气/可透视邻居的面；树叶在树叶与实心方块之间剔除；玻璃在玻璃与实心方块之间剔除；水在空气/玻璃/自身之间按规则出表面。越出 912 × 912 数组的边界按实心处理、顶部按空气处理，因此不生成假的外部切面与底面。每个面按方块实际模型位置摆放，顶点色 = 线性化染色 × 固定方向明暗（顶 1.0、南北 0.86、东西 0.74、底 0.55）。
5. **glTF 分层**：每片 GLB 内最多四个 primitive — `atlas_opaque`、`atlas_cutout`（`alphaMode=MASK`, cutoff 0.5，双面）、`atlas_glass`（`alphaMode=BLEND`，双面）、`water`（无贴图，线性基色 `[0.055, 0.31, 0.32, 0.80]`，双面）。全部使用 `KHR_materials_unlit`，外链共享 `../data/atlas.png`，不向每片重复打包贴图。
6. **3D Tiles 组装**（[`pipeline/make_tileset.py`](pipeline/make_tileset.py)）：根 `transform` 为本机计算的 WGS84 ENU→ECEF 列主序矩阵；叶瓦片 `content.uri = tiles/tNN_NN.glb`，局部 ENU 盒 = E∈[X0,X1]、N∈[912−Z1, 912−Z0]、U∈[1,261]。glTF 顶点写成 `(E, U, −N)`，由 Cesium 的 Y-up→Z-up 变换还原成局部 ENU。
7. **附加导出**（[`pipeline/make_exports.py`](pipeline/make_exports.py)）：建筑 GeoJSON（本地 ENU → ECEF → WGS84 反算）与调色板计数 CSV。

整套 GLB 生成在 8 进程下约 **3.7 秒**；主要工作是前面的模型烘焙与规则校验。

## 重跑管线

在项目根目录、PowerShell 中（Cesium/3D Tiles 部分）：

```powershell
$PY = 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe'   # 需 numpy + Pillow；nbtlib 仅原工程用
& $PY pipeline\extract_meta.py        # 从 audit.json 提取 palette / 建筑
& $PY pipeline\build_atlas.py         # 解析 1.21.4 模型 + 生成 2048² 图集 + compiled_quads.pkl
& $PY pipeline\build_tiles.py --workers 8   # 写出 tiles/*.glb 与 build_stats.json
& $PY pipeline\make_tileset.py        # 写出 tileset.json（默认读 data/georef.json 的锚点）
& $PY pipeline\make_exports.py        # 写出 exports/*.geojson 与 *.csv
node tools\bench.mjs                  # 可选：性能与交互回归（需要先启动服务器）
```

ArcScene 10.8 兼容包由另一组脚本生成（用 ArcGIS 自带 Python 2.7，详见 [`arcgis/README.md`](arcgis/README.md)）：

```powershell
& $PY pipeline\build_arcgis_atlas.py
# 对 zone 0..24 运行 arcgis_export.py --zone <n> --atlas arcgis\atlas.png --out arcgis\_work_zones
& 'C:\Python27\ArcGIS10.8\python.exe' pipeline\arcgis_import_zones.py <gdb> arcgis\_work_zones\dae
& 'C:\Python27\ArcGIS10.8\python.exe' pipeline\arcgis_finalize.py
& $PY pipeline\make_arcgis_guide.py
```

只重烘某一片可加 `--only 7,7`（行,列）。如需把场景摆到别处：改 [`data/georef.json`](data/georef.json) 的经纬度/高度后重跑 `make_tileset.py`，或 `make_tileset.py --lat 23.10 --lon 113.30 --height 0`；GLB 无需重建。查看器脚注的锚点文字目前写死在 `viewer/index.html`，改锚点后同步修改。

## 地理配准、比例与数据性质

- **数据性质**：这是 `E:\mcbuild\ImperialGarden` 程序化生成/搭建的原创虚拟园林，不是实测地理数据。锚点、比例与坐标只是把场景放进 GIS 的约定。
- **默认锚点**：`39.9163°N, 116.3972°E, h=0 m`（WGS84，北京附近），仅为符号性的虚拟锚点；`data/georef.json` 内明确注明。
- **比例**：本交付按 **1 方块 = 1 名义米**。交接文档早先试验过 2 格/米；若采用该约定，整个场景应整体缩放 0.5（并相应改写 transform 前三列），面积与体积换算会改变。当前未缩放。
- **坐标**：局部 ENU 原点 = 数组 y 底、z 北、x 西的角点；`E = MC x + 456`，`N = 456 − MC z`，`U = MC y + 64`。覆盖 912 m × 912 m × 260 m 的名义局部包络（约 0.83 km²）。数学上建筑 GeoJSON 是 WGS84 点，用于和 Tileset 对齐；因为锚点是虚拟的，其经纬度不要当成真实遗址坐标。

## 精度边界（写论文/汇报时请如实说明）

- **不是逐方块简单立方体**：不透明整方块、楼梯、半砖、活板门、栅栏、栅栏门、墙、地毯、压力板、花盆、盆栽、灯笼、锁链、海泡菜、珊瑚扇、藤蔓、烛台、睡莲、竹、粉簇、部分方块实体模型（书架、信标等）均使用原版 1.21.4 烘焙模型；渲染形状与原版一致。
- **树叶**：按外层可见面剔除（树叶-树叶之间不画内面），是可透视的 cutout 外观；与原版 fancy 模式显示的叶片内面不同，但外表轮廓一致。
- **水**：全部是 `water[level=0]` 静态水体；用无动画的平色半透明材质，顶面略降到 0.875 格；没有水流动画、反射或水下雾。原版水的蓝绿染色由自定义材质代替。
- **渲染**：`KHR_materials_unlit` 风格，只做了方向性明暗与染色，没有逐顶点环境光遮蔽（AO）、平滑光照、阴影、动画贴图、发光 bloom。贴图本身保留原版像素细节。玻璃半透明、树叶/植物镂空按 glTF alpha 规则实现。
- **没有的东西**：实体（玩家、生物、物品、画、盔甲架）、方块实体 NBT（箱子内容、告示牌文字、刷怪笼等）不参与；该阵列本来只存方块状态。此输出是可视化的**外壳/外观网格**，不是水密实体：底面与数组外侧被剔除，因此不能用网格闭合性算体积；体积/挖填方分析应回到 `site45.npy`。
- **范围**：只转换了 912 × 912 的设计数组（等价 57 × 57 个满区块）。存档 `Qionghua45` 有 58 × 58 = 3,364 个区块记录，外围半填充边缘区块中安装脚本补的平地石/水底层（约 8 格宽外圈）不在模型内；核心内容完整。`site45.npy` 是生成时快照，若你之后在游戏里手改了 Qionghua45，需要从存档重新导出体素数组再跑管线。
- **版本**：本管线解析的是本机 1.21.4 客户端 jar；其他版本模型可能不同，需重新烘焙验证。
- **许可**：方块贴图/模型来自本机 Mojang Minecraft 1.21.4 客户端；本目录的图集与 GLB 派生自这些资产，仅适合个人学习/研究/课程展示，公开分发或上线前请确认 Mojang 资产条款，或改用自绘材质。CesiumJS 为 Apache-2.0。

## 公开代码仓库怎么复现

公开仓库 [`Prqingyu/qionghua-gis`](https://github.com/Prqingyu/qionghua-gis) 有意不包含 225 片 GLB、任一 atlas 贴图和 ArcGIS 文件地理数据库（它们依赖 Mojang 客户端贴图）。在合法持有 Minecraft Java 1.21.4 客户端与 Qionghua45 源数组的机器上，装好 NumPy、Pillow 与本机 Minecraft 客户端后，按上面「重跑管线」依次运行，即可重建全部成果；或者从私有完整包 [`Prqingyu/qionghua-gis-full`](https://github.com/Prqingyu/qionghua-gis-full) 直接取得成品。`data/world_meta.json`、`data/georef.json`、`exports/`、`reports/` 和 `arcgis/zones_guide.png` 等不含贴图的资料在两个仓库都有。

## 复现环境

- Windows，Python 3.12.10（原工程 `.venv`：NumPy 2.5.5、Pillow 13.0.0、nbtlib 2.0.4）；Node v24.18.0。
- CesiumJS 1.148.1（`viewer/vendor/cesium` 为本地离线拷贝）；`playwright-core` 仅用于自动化截图与性能测试。
- 实测硬件：NVIDIA GeForce RTX 5080 Laptop GPU，16,303 MiB 显存，驱动 610.88；Edge 159.0.4402.72 无头，`--use-angle=d3d11` 走硬件 D3D11。
