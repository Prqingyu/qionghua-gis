# 琼华宫 · 体素三维 GIS（Qionghua GIS）

把原创皇家园林设计 **ImperialGarden / Qionghua29**（Minecraft Java 1.21.4，912 × 912 × 260 格、3,863 万个非空气方块、254 种方块状态）按 1:1 原始体素分辨率转换为 **OGC 3D Tiles 1.1** 与 **ArcScene 10.8 MultiPatch** 的开源工具链、查看器与文档。

**在线地图：<https://prqingyu.github.io/qionghua-gis/>**（GitHub Pages）。需要支持 WebGL2 的桌面 Edge / Chrome；首次加载要把约 484 MiB 的场景资源下载到浏览器缓存，之后会快一些。页面提供 44 处建筑索引、点选飞行、场景标牌与米制参考网格。

设计与体素模型 **© 2026 Prqingyu**。`main` 分支放工具链、查看器、文档与无贴图导出；在线地图所需的运行资产在公开仓库的 **`gh-pages` 分支**（`viewer/`、`tileset.json`、225 片 GLB、`data/atlas.png`、`data/world_meta.json`、`data/georef.json`），由 GitHub Pages 直接提供。贴图来自本机 Minecraft Java 1.21.4 客户端，版权属于 Mojang/Microsoft；完整 ArcScene 文件地理数据库等仍只保存在私有仓库 [`Prqingyu/qionghua-gis-full`](https://github.com/Prqingyu/qionghua-gis-full)。用自己的 Minecraft 客户端与体素源数据，可以从 `main` 重建全部成品。

![总览](reports/shots/overview.png)

![琼华宫](reports/shots/b08-qionghua.png)

## 这个仓库里有什么

| 路径 | 内容 |
|---|---|
| [`pipeline/`](pipeline) | 完整转换管线：1.21.4 方块模型烘焙（`mcassets.py`）、图集构建（`build_atlas.py`）、NumPy 面剔除网格化与 GLB 写出（`build_tiles.py`）、3D Tiles 组装（`make_tileset.py`）、建筑 GeoJSON/调色板 CSV（`make_exports.py`）、ArcScene COLLADA→MultiPatch 管线（`arcgis_export.py`、`build_arcgis_atlas.py`、`arcgis_import_zones.py`、`arcgis_finalize.py`、`make_arcgis_guide.py`） |
| [`viewer/`](viewer) | 深色像素方块风 CesiumJS 1.148.1 查看器（本地离线 Cesium 资源，含 LICENSE）；底部 44 处建筑索引可点选飞行、场景标牌、100 m 参考网格 |
| [`data/`](data) | 不含贴图的元数据：调色板/建筑表 `world_meta.json`、虚拟锚点 `georef.json`、图集 UV 索引 `atlas_index.json`、构建实测 `build_stats.json` |
| [`exports/`](exports) | 无贴图矢量数据：`qionghua_buildings.geojson`（44 处建筑，WGS84 点要素）、`qionghua_palette.csv`（255 条调色板、状态类别、计数） |
| [`reports/`](reports) | [`实测报告.md`](reports/实测报告.md)、`arcgis_validate.log`、`bench.log` 与查看器/ArcScene 引擎实拍截图（含修复前后对照） |
| [`arcgis/`](arcgis) | [`README.md`](arcgis/README.md) ArcScene 10.8 加载说明与渲染修复记录；`zones_guide.png`（5×5 分区索引）、`zones_index.csv`、`zones_check.json`（ArcPy 校验记录）、`atlas.json`（1024 图集布局参数） |
| [`tools/`](tools) | `serve.mjs` 零依赖本地静态服务器；`shot.mjs` / `explore.mjs` / `bench.mjs` 无头 Edge 自动化截图与基准（需要 `npm install` 和 `playwright-core`） |
| [`package.json`](package.json) | CesiumJS 1.148.1 与 `playwright-core` 依赖声明（浏览器查看器实际使用 `viewer/vendor/cesium`，无需再联网） |
| `gh-pages` 分支 | GitHub Pages 在线站点：`index.html`（跳转到查看器）、`viewer/`、`tileset.json`、225 片 GLB、`data/atlas.png`、`data/world_meta.json`、`data/georef.json`；约 484 MiB |

**不包含**：`tiles/*.glb`、`data/atlas.png`、`arcgis/atlas.png`、`arcgis/*.gdb`、`data/compiled_quads.pkl`，以及任何 Minecraft 客户端资源。公开仓库里的 `start-viewer.cmd` 和 `viewer/index.html` 在重建出 `tileset.json`、`tiles/`、`data/atlas.png` 之前无法显示完整场景，这是有意为之。`.lyr` 也不再提供：ArcMap/ArcPy 生成的 `.lyr` 只带 2D 符号，不能正确显示 ArcScene 内嵌贴图，请在 ArcScene 里用 Add Data 直接添加 GDB 要素类。

上面“不包含”指 **`main` 分支**；为了在线地图可直接运行，Cesium 运行所需的 225 片 GLB、`data/atlas.png` 与查看器静态文件已经部署在公开仓库的 **`gh-pages` 分支**，所以它们也能通过 GitHub Pages 的 URL 获取。ArcScene 的 `.gdb`、`.lyr`、`arcgis/atlas.png` 与重建中间件仍不在公开仓库。

## 实测结果（来自私有完整包）

| 项目 | 实测值 |
|---|---:|
| 源数组（y, z, x，uint8 调色板索引） | 260 × 912 × 912 = 216,253,440 格位 |
| 非空气方块 | 38,636,035（17.87%） |
| 基础方块 / 状态 | 131 种 / 254 种非空气状态（另含空气共 255 条 palette） |
| 3D Tiles | OGC 3D Tiles 1.1；225 片 GLB（15 × 15，每片 64 × 64 格，边缘 16 格） |
| 四边形 / 三角形 | 4,343,458 / **8,686,916** |
| 分层四边形 | 不透明 3,194,134；镂空 833,206；玻璃 42,300；水 273,818 |
| GLB 几何总量 | 494,456,216 B（471.6 MiB）；单片 64 KB – 11.22 MB，平均 2.20 MB |
| Cesium 图集 | 2048 × 2048 RGBA PNG（129 张原版 1.21.4 贴图，64 px 瓦片 + 32 px 复制边，95 KB） |
| 顶点格式 | 24 B/顶点：位置 float32×3、UV float32×2、顶点色 uint8×4；uint32 索引；`KHR_materials_unlit` |
| 浏览器运行内存（Cesium 统计） | 516.1 MB（几何 493.8 MB + 贴图 22.4 MB），225 片全部加载 |
| CesiumJS 实测 | Edge 159 无头，ANGLE D3D11，RTX 5080 Laptop 16 GB：1600×1000 **188.8 fps**（载入 4.0 s）；2560×1600 **189.7 fps**（2.95 s 热缓存） |
| ArcScene 10.8 兼容包 | `Qionghua_ArcScene10.8.gdb`：25 个 MultiPatch 要素类（5 × 5 分区，每区 192 × 192 格），25 个要素，共 8,686,916 三角，437.0 MB（416.8 MiB）、140 个文件；EPSG:32650；1024 × 1024 不透明图集（4 MiB） |
| ArcScene 实际渲染校验 | 用 ArcGIS Desktop 10.8 自带 `SceneControl` 默认图层属性渲染最终库：`zone01_01`（657,034 三角）与 `zone01_02` 均完整显示；样片 `t00_14` 的石/苔/水颜色与图集对应。截图见 `reports/shots/arcscene_embedded_zone01_01.png`、`arcscene_embedded_zone01_02.png` 及修复前 `arcscene_embedded_zone01_01_before_fix.png` |

体素类别：不透明整方块 36,404,047（94.22%）；水 1,112,561；树叶 968,971；异形/薄型方块 109,327（0.28%）；染色玻璃 35,403；小装饰 5,726。若把每个非空气方块各自当立方体导出是 4.64 亿三角；剔除遮挡面后实际 869 万三角，约为 1/53。

## 坐标与精度

- 这是原创虚拟园林，不是实测遗址。默认 **虚拟锚点**：`39.9163°N, 116.3972°E, h=0 m`，位于 WGS84 椭球，只用于把场景摆到地球上；1 方块 = 1 名义米。改 [`data/georef.json`](data/georef.json) 后重跑 `pipeline/make_tileset.py --lat <deg> --lon <deg> --height <m>` 即可换位置，GLB 无需重建。
- Cesium 局部 ENU：`E = MC x + 456`，`N = 456 − MC z`，`U = MC y + 64`；根 `transform` 是 ENU→ECEF 列主序矩阵，glTF 顶点以 `(E, U, −N)` 写入、由 Y-up→Z-up 还原。
- ArcScene 包用 `WGS_1984_UTM_Zone_50N`（EPSG:32650）工程坐标：`X = 500000 + (MC x + 456)`，`Y = 4400000 + (456 − MC z)`，`Z = MC y + 64`。
- 几何由原版 1.21.4 blockstates / models JSON 烘焙：254 个状态全部解析成功，楼梯、半砖、活板门、栅栏、栅栏门、墙、压力板、地毯、十字植物、盆栽、灯笼、锁链、海泡菜、珊瑚扇、藤蔓、烛台、睡莲、竹等）是真实原版模型形状，不是单位立方体替代。
- 输出是可见外壳/外观网格，不是水密实体：实心内部面、数组外侧切面与底面已剔除；体积/挖填方等分析请回退到体素数组。
- 树叶按外表面剔除（叶片之间不画内面）；水是静态半透明材质、顶面高 0.875 格；全局用 `KHR_materials_unlit` + 方向明暗/染色烘进顶点色，没有 AO、阴影、发光泛光或动画贴图；不含游戏实体和方块实体 NBT。
- 转换范围是 912 × 912 的设计数组（等价 57 × 57 个满区块）。存档 `Qionghua29` 的 58 × 58 = 3,364 个区块记录中，外围半填充边缘区块里安装脚本补的约 8 格宽平地底层不在模型内；`site29.npy` 是安装到存档时的快照，若之后在游戏里手改方块需从存档重新导出。
- `arcgis/atlas.png` 是 ArcScene 专用 1024 × 1024 全不透明 RGBA 变体：129 张贴图重排到 12 列 × 80 px 格（64 px 贴图 + 8 px 复制边，4 MiB，低于默认 16 MiB 纹理内存上限），染色烘进 RGB，透明像素用最近不透明色填充，槽位 129 是青绿水纹。ArcScene 包没有 Cesium 版的逐面明暗，玻璃与薄片植物变成不透明；这些是为让旧版 MultiPatch 在默认设置下正确显示所做的取舍，差异详见 [`arcgis/README.md`](arcgis/README.md)。

## 从公开仓库重建

要求：Windows 10/11、Python 3.12（NumPy + Pillow）、Node.js 24（仅查看器/工具需要）；需要合法的 Minecraft Java 1.21.4 客户端与本机 `site29.npy` 快照（不出现在公开仓库；路径可用 `--site` 覆写）。各脚本默认路径按原制作机写成 `E:\mcbuild\ImperialGarden\...` 与 `E:\.minecraft\versions\1.21.4-Fabric\1.21.4-Fabric.jar`，换机器请改 `pipeline/mcassets.py` 的 `JAR` 与命令的 `--site`。

```powershell
$PY = 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe'
& $PY pipeline\extract_meta.py
& $PY pipeline\build_atlas.py
& $PY pipeline\build_tiles.py --workers 8
& $PY pipeline\make_tileset.py
& $PY pipeline\make_exports.py
node tools\serve.mjs --open        # http://127.0.0.1:5173/viewer/index.html
```

ArcScene 10.8 兼容包（需要 ArcGIS Desktop 10.8 + 3D Analyst，自带 Python 2.7）：

```powershell
& $PY pipeline\build_arcgis_atlas.py
# zone = 0..24 分别执行：
& $PY pipeline\arcgis_export.py --out arcgis\_work_zones --zone 12 --atlas arcgis\atlas.png
& 'C:\Python27\ArcGIS10.8\python.exe' pipeline\arcgis_import_zones.py arcgis\Qionghua_ArcScene10.8.gdb arcgis\_work_zones\dae zone02_02
& 'C:\Python27\ArcGIS10.8\python.exe' pipeline\arcgis_finalize.py
& $PY pipeline\make_arcgis_guide.py
```

## 许可与署名

- 园林方案、体素设计、代码：**© 2026 Prqingyu**。当前仓库暂未附加开源许可证，默认保留全部权利；如需复用请联系作者（GitHub [@Prqingyu](https://github.com/Prqingyu)）。
- CesiumJS：Apache-2.0，许可证随 `viewer/vendor/cesium/LICENSE.md`。
- Minecraft 方块模型/贴图：© Mojang/Microsoft，未在本仓库分发；`pipeline` 只从本机持有的客户端资源读取并烘焙，公开分发任何含这些资产的产物前请自行确认权利。
