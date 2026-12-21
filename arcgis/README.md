# ArcScene 10.8 兼容包 · Qionghua29

ArcGIS Desktop 10.8 的 ArcScene / ArcGlobe 不认识 OGC 3D Tiles 1.1，也不认识 glTF。这里把同一份全分辨率体素网格转换成 **ArcGIS 10.8 可直接打开的 MultiPatch 文件地理数据库**：全图 8,686,916 个三角形，没有任何几何降采样，只按 5 × 5 = 25 个区（每区 192 × 192 格，3 × 3 个 64 格瓦片）切开，避免 32 位 ArcScene 一次加载整图。

![分区索引](zones_guide.png)

## 直接用 ArcScene 浏览

1. 启动 **ArcScene 10.8**（需要 3D Analyst；本机已确认可用）。`ArcScene.exe` 若弹出 Getting Started，关掉即可。
2. 工具栏 **Add Data（＋）** → 选 `arcgis/Qionghua_ArcScene10.8.gdb` → 选择要看的区，例如：
   - `zone01_02` —— 琼华宫、天枢阁、司命阁、披霞亭、留云斋，76.6 万三角，宫苑北段最密集的一片；
   - `zone02_02` —— 承天门、朝日楼、太仪殿、东序，74.0 万三角，中轴礼制核心；
   - `zone03_02` —— 照水门与南入口，27.8 万三角；
   - `zone01_03` —— 东区栖霞寝堂、松窗书斋、倚翠楼等园居组团，69.6 万三角；
   - `zone01_01` —— 西北山区的司辰阁、引仙台、石室、观瀑台，65.7 万三角。
3. 右侧列表右键该图层 → **Zoom To Layer**（或双击图层）；场景背景可在 Scene Properties 里改深色。鼠标操作同 ArcScene 默认：左键旋转、中键/滚轮缩放、右键拖动平移。
4. **一次只加 1 个区**；相邻两区最多同时加 2–3 个（每个要素类只有一个 MultiPatch 要素）。看别处时移除上一个图层。全部 25 个区同时加载相当于把 869 万三角全塞进 32 位 ArcScene，不在本包可承受范围内。

> **不要用 `.lyr` 打开。** 本包不再提供 `.lyr` 图层文件：从 ArcMap / ArcPy 保存出来的 `.lyr` 带的是 2D 符号渲染器，在 ArcScene 中不会调用 MultiPatch 内嵌材质贴图，画面会退化成线框/单色。必须用 Add Data 直接选 `.gdb` 里的要素类。

## 文件与坐标

- `Qionghua_ArcScene10.8.gdb`：25 个 MultiPatch 要素类 `zone00_00 … zone04_04`；140 个文件，约 437.0 MB（416.8 MiB）。
- `atlas.png`：ArcScene 专用的 **1024 × 1024 全不透明 RGBA** 贴图集（129 张方块贴图重排 + 槽位 129 青绿水纹贴图），约 123 KB；每格 64 px、8 px 复制边、12 列 × 80 px = 960 px 占位；全部 alpha = 255。
- `atlas.json`：图集布局参数（格子大小、列数、水纹块 UV）。
- `zones_index.csv`：每区行列、三角数、MC 世界坐标范围、投影坐标范围、所含建筑名称。
- `zones_guide.png`：上面这张 5 × 5 分区索引图；R0→R4 由北向南，C0→C4 由西向东。
- `zones_check.json`：ArcPy 写出的校验记录，每区要素数 = 1、shapeType = MultiPatch、空间参考与 XYZ 范围。

**空间参考**：`WGS_1984_UTM_Zone_50N`（EPSG:32650）。这是把虚拟场景放进工程坐标系的约定，不是遗址实测位置。每个区是 192 m × 192 m 的名义方格：

| 方向 | 公式 | 备注 |
|---|---|---|
| ArcGIS X（东） | `500000 + (MC x + 456)` | 即 `500456 + MC x` |
| ArcGIS Y（北） | `4400000 + (456 − MC z)` | 即 `4400456 − MC z` |
| ArcGIS Z（上） | `MC y + 64` | 1 格 = 1 名义米；MC 设计内容 z 向上到 190 → Z 到 254 左右 |

所有 25 区三角形数之和为 **8,686,916**，与 Cesium 3D Tiles 网格完全一致；导入后每区一个 MultiPatch、坐标系正确、无空几何（`zones_check.json`）。本机由 ArcGIS 10.8 自带 Python 2.7.16（32 位）+ ArcPy + 3D Analyst 导入；ArcObjects .NET (`IGeneralMultiPatchInfo`) 读回最终库：`zone01_01` 为 1 个 patch（type 6 Triangles）、1 个 Material、`IsMaterialTextured=True`、贴图 1024 × 1024 × 4 B、transparency 0%、CullBackface=False，纹理顶点 1,971,102 个全部有 UV（479 个唯一 UV 值）；颜色贴图区与 `atlas.png` 对应。

## 2026-12-21 修复记录（前两版为何渲染异常）

第一版在 ArcScene 中只看到金色线框、水面和零星碎片；第二版小幅变好但仍缺表面。用 ArcObjects 读回最终 MultiPatch 与 ArcGIS Desktop 自带 `SceneControl` 按默认图层属性重渲染后，定位到三个独立问题并全部修掉：

1. **带纹理材质混用无贴图材质 → UV 被折叠。** 第一版 DAE 里同时有带纹理材质和一个纯青绿无贴图的 `mat_water`，ArcGIS 10.8 的 `Import3DFiles` 会把整份模型的逐面 TEXCOORD 折叠成单个 moss_block 贴图块；且缺 `bind_vertex_input`。现在 DAE 只有**一个带纹理的 phong 材质**，所有三角形（含水面）都有显式 UV，并在场景实例中写 `<bind_vertex_input semantic="uv0" input_semantic="TEXCOORD" input_set="0"/>`。水体改为在贴图集槽位 129 采样青绿水纹贴图。
2. **V 方向反了 → 表面采到别的格子或透明区。** 实测 ArcGIS 10.8 `Import3DFiles_3d(..., y_is_up="Y_IS_UP")` 会把 DAE 的 V 存成 `1 − V`，而 ArcScene 绘制时按存下来的 V 自上而下取样。第二版直接写顶部向下的 V，结果本该取绿色苔藓的格子取成了红陶块，很多取到图集外的透明/空白区，于是大片消失、错色。现在 `arcgis_export.py` 在写 DAE 前预先翻转 V（`v_out = 1 − v_atlas`），导入后库里的 UV 正好等于图集坐标；`t00_14` 样片由红色错图变成正确的苔绿+水纹，`zone01_01` 整区完整显示。
3. **默认 16 MiB 纹理内存上限。** ArcObjects 读回新图层的 `I3DProperties` 默认值：`MaxTextureMemory = 16777216` B、`TextureDisplayType = esriTextureJPEG`。最初的 2048 × 2048 RGBA 图集是 16,777,216 B，还没算 mipmap 就顶满上限，直接 Add Data 得到的默认图层（用户不会先手工调大内存）无法正常显示。现在把 129 张贴图重排成 **1024 × 1024**（4 MiB，加 mip 约 5.3 MiB），并全部做成不透明 RGB 像素（alpha=255），默认 JPEG 纹理显示路径不会丢透明通道；水体不透明青绿，玻璃为不透明着色玻璃，树叶/草/蕨的染色烘进 RGB、透明孔用最近的不透明像素颜色填充。原 `.lyr` 由 ArcPy 的 2D 图层保存而来，`symbologyType=OTHER`，也不能用，故删除。

修复后验证（同一台机器、ArcGIS Desktop 10.8 的 32 位运行时）：

- `t00_14`（石、苔藓、水，1297 个四边形不透明 + 132 个水四边形）导入后用 `ArcGIS.Controls.SceneControl` 以**默认图层属性**（16 MiB 上限、默认 JPEG 纹理、默认光照）渲染，显示完整地表，苔藓为橄榄绿、水为深青色，不再发红或缺失。
- `zone01_01`（657,034 三角）用同一默认 SceneControl 渲染成功，完整显示西北山区的灰色山石、亭台、黄/青屋顶、绿树与红叶/樱花，附图为该次嵌入 SceneControl 的实际渲染截图（不是交互 ArcScene 窗口截图）。
- `zone01_01` 样片 `IGeneralMultiPatchInfo` 读回：`PatchCount=1`、`MaterialCount=1`、`IsMaterialTextured=True`、`MaterialTextureRowCount=ColumnCount=1024`、`MaterialTextureBytesPerPixel=4`、`MaterialTransparencyPercent=0`、`MaterialCullBackface=False`；`TextureVertexCount=VertexCount=1,971,102`，唯一 UV 479 个，范围 x 0.0078–0.9297、y 0.0078–0.8516（ArcGIS 数据库里存的值已等于新图集的自上而下坐标），全部非零。
- ArcPy 逐区校验 25 个要素类均 1 要素、类型 MultiPatch、CRS 与 XYZ 范围正确；各区 DAE 由同一个导出器生成，全部按 1024 图集 + V 预翻转 + 单材质导出并重新导入。

**残余限制（仅 ArcScene 包）**：

- ArcScene 10.8 MultiPatch 不读取 glTF 的逐面顶点色，所以 Cesium 版里逐面明暗（顶亮、侧面按朝向压暗）没有了，由 ArcScene 的固定光照决定，整体更平、更暗；玻璃不再半透明；花草、藤蔓、灯笼、锁链等薄片模型原本用 alpha 镂空，这里靠颜色外扩做成实心薄片，轮廓会比 Cesium 版略“胖”，交叉面处可能看到小色片；樱花叶、水滴等带透明纹理同样实心化。
- 水体是槽位 129 的青绿水纹贴图，不透明、不参与透明混合；河道里被水遮住的底面不会透出。
- 导入用 `Import3DFiles_3d` + `Y_IS_UP`；10.8 实测坐标映射为 DAE `(x,y,z) → (x, −y, −z)`，构建脚本已反向补偿。如果你自己用其他工具再转一次 DAE，不要直接照搬坐标与 V。
- 32 位 ArcScene 一次只适合 1 个区（2–3 个相邻区已是上限），整图请用 Cesium 版或分 25 次看。

## 重建步骤（本机已跑通）

```powershell
$PY = 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe'          # Python 3：出 DAE
$PY27 = 'C:\Python27\ArcGIS10.8\python.exe'                         # ArcGIS 10.8 的 32 位 Python 2.7 + ArcPy

& $PY pipeline\build_arcgis_atlas.py                                # 染色、透明孔填充、重排 → arcgis\atlas.png（1024²，全不透明）
# zone 0..24 各跑一次；每区 3×3 瓦片
& $PY pipeline\arcgis_export.py --out arcgis\_work_zones --zone 0 --atlas arcgis\atlas.png --zone-tiles 3
# ↓ 对 zone0..24 逐个（或 32 位 Python 长跑，不稳时每区一个进程）
& $PY27 pipeline\arcgis_import_zones.py arcgis\Qionghua_ArcScene10.8.gdb arcgis\_work_zones\dae zone00_00
& $PY27 pipeline\arcgis_finalize.py                                 # 校验 25 区，写 zones_check.json（不再生成 .lyr）
& $PY pipeline\make_arcgis_guide.py                                 # zones_index.csv + zones_guide.png
```

`arcgis_export.py` 默认从 `E:\mcbuild\ImperialGarden\.local\site29.npy` 读体素快照，使用 `data/compiled_quads.pkl` 里已烘焙的方块模型四边形；各区的层四边形数、顶点数写在 `_work_zones/zone*.json`。`_work_zones/`、未采用的中间 GDB 等已清理，不在交付内。

## 已做与未做

- 已做：25 区按最终格式全部导入；ArcPy 校验；ArcObjects 读回几何/材质/UV；ArcGIS Desktop `SceneControl` 默认设置实际渲染 `t00_14` 与 `zone01_01` 并保存截图；与修复前渲染对比确认问题闭环。
- 未做：没有用屏幕键盘/鼠标操作独立的 ArcScene 窗口另截总览；包内验证图是嵌入的 ArcGIS `SceneControl` 渲染图，同一 10.8 3D 引擎、同一默认图层属性。按上面步骤 Add Data 即可。
