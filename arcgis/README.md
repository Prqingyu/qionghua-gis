# ArcScene 10.8 兼容包 · Qionghua29

ArcGIS Desktop 10.8 的 ArcScene / ArcGlobe 不认识 OGC 3D Tiles 1.1，也不认识 glTF。这里把同一份全分辨率体素网格转换成 **ArcGIS 10.8 可直接打开的 MultiPatch 文件地理数据库**：全图仍为 8,686,916 个三角形，没有任何几何降采样，只按 5 × 5 = 25 个区（每区 192 × 192 格，3 × 3 个 64 格瓦片）切开，避免 32 位 ArcScene 一次加载整图。

![分区索引](zones_guide.png)

## 直接用 ArcScene 浏览

1. 启动 **ArcScene 10.8**（需要 3D Analyst；本机已确认可用）。`ArcScene.exe` 若弹出 Getting Started，关掉即可。
2. 工具栏 **Add Data（＋）** → 选 `arcgis/Qionghua_ArcScene10.8.gdb` → 选择要看的区，例如：
   - `zone01_02` —— 琼华宫、天枢阁、司命阁、披霞亭、留云斋，76.6 万三角，宫苑北段最密集的一片；
   - `zone02_02` —— 承天门、朝日楼、太仪殿、东序，74.0 万三角，中轴礼制核心；
   - `zone03_02` —— 照水门与南入口，27.8 万三角；
   - `zone01_03` —— 东区栖霞寝堂、松窗书斋、倚翠楼等园居组团，69.6 万三角。
3. 右侧列表右键该图层 → **Zoom To Layer**（或双击图层）；场景背景可在 Scene Properties 里改深色。鼠标操作同 ArcScene 默认：左键旋转、中键/滚轮缩放、右键拖动平移。
4. **一次只加 1 个区**；相邻两区最多同时加 2–3 个（每个要素类只有一个 MultiPatch 要素）。看别处时移除上一个图层。全部 25 个区同时加载相当于把 869 万三角全塞进 32 位 ArcScene，不在本包可承受范围内。

`arcgis/layers/` 里另有 25 个同名 `.lyr` 图层文件（记录本机 GDB 绝对路径，快捷备用）。如果 `.lyr` 打开后符号或贴图不是预期，直接把 `.gdb` 里的要素类用 Add Data 加进场景即可，不要用 `.lyr`；GDB 挪动位置后 `.lyr` 也需要重建。

## 文件与坐标

- `Qionghua_ArcScene10.8.gdb`：25 个 MultiPatch 要素类 `zone00_00 … zone04_04`；140 个文件，约 439.4 MB（419.0 MiB）。
- `layers/zone*.lyr`：25 个图层文件（约 6 KB/个，记录 GDB 绝对路径；GDB 挪位置后需要重建）。
- `zones_index.csv`：每区行列、三角数、MC 世界坐标范围、投影坐标范围、所含建筑名称。
- `zones_guide.png`：上面这张 5 × 5 分区索引图；R0→R4 由北向南，C0→C4 由西向东。
- `zones_check.json`：ArcPy 写出的校验记录，每区要素数 = 1、shapeType = MultiPatch、空间参考与 XYZ 范围。
- `atlas.png`：ArcScene 包专用的 2048 × 2048 贴图集（129 张方块贴图 + 槽位 129 的青绿色水面贴图）；和 Cesium 包的区别见下。

> **2026-12-21 修复记录**：最初一版 GDB 在 ArcScene 中出现大面积只显示金色线框/水面、建筑表面缺失。原因是 DAE 里同时放了带纹理材质和不带纹理的纯色水材质，ArcGIS 10.8 的 `Import3DFiles` 会把整份模型的逐面 TEXCOORD 折叠成单个 moss_block 贴图块；同时第一版缺少 `bind_vertex_input`。现在 ArcGIS 导出改为**全模型单一带纹理 phong 材质 + 显式 `bind_vertex_input`**，水体也采样贴图集槽位 129 的水纹块，并已按此重建全部 25 区。若你手上还是旧版 GDB 或旧的 ArcScene 窗口，请关闭后重新打开本 GDB。

**空间参考**：`WGS_1984_UTM_Zone_50N`（EPSG:32650）。这是把虚拟场景放进工程坐标系的约定，不是遗址实测位置。每个区是 192 m × 192 m 的名义方格：

| 方向 | 公式 | 备注 |
|---|---|---|
| ArcGIS X（东） | `500000 + (MC x + 456)` | 即 `500456 + MC x` |
| ArcGIS Y（北） | `4400000 + (456 − MC z)` | 即 `4400456 − MC z` |
| ArcGIS Z（上） | `MC y + 64` | 1 格 = 1 名义米；MC 设计内容 z 向上到 190 → Z 到 254 左右 |

所有 25 区三角形数之和为 **8,686,916**，与 Cesium 3D Tiles 网格完全一致；导入后每区一个 MultiPatch、坐标系正确、无空几何（`zones_check.json`）。本机实测导入由 ArcGIS 10.8 自带 Python 2.7.16（32 位）+ ArcPy + 3D Analyst 完成，各区约 3.5–12 秒，25 区逐个独立进程导入（其中一个区遇到一次 ArcGIS 瞬态崩溃，重跑成功）。对修复版样片执行 `arcpy.MultipatchToCollada_conversion` 回读，ArcGIS 将纹理重新打包为 814 KB PNG 并写入 DAE 引用，UV 数量不再折叠，确认贴图与逐面 UV 随 MultiPatch 存进 FGDB。

## 与 Cesium 版的保真差别（仅 ArcScene 兼容包）

- ArcScene 10.8 的 MultiPatch 不吃 glTF 的顶点颜色。这里把树叶/草/蕨的染色直接烘进 `arcgis/atlas.png`；树叶贴图的透明孔用叶片平均色填实（变成实心叶冠贴图），避免不支持 alpha 镂空时出现白块或黑洞。
- 没有逐面方向明暗（Cesium 版的顶点色明暗），由 ArcScene 自己的光照决定；玻璃使用带 alpha 的贴图；部分小植物、灯笼、锁链等十字/细部若 ArcScene 忽略 PNG alpha，会显示为带背景的小片，这是旧版 MultiPatch 材质能力的限制。
- 水体在 ArcGIS 中是 `atlas.png` 槽位 129 的青绿色水纹贴图（原第一版的独立纯色材质会把整份 DAE 的 UV 弄丢，已废弃），不透明、不参与透明混合，露出的河湖比 Cesium 版更实。
- 导入是通过 `Import3DFiles_3d` + `Y_IS_UP` 完成；实测 10.8 会把 DAE 的 (x,y,z) 映射成 MultiPatch 的 (x,−y,−z)，构建脚本已经反向补偿。如果你自己用其他工具再转一次 DAE，不要直接照搬坐标。

## 重建步骤（本机已跑通）

```powershell
$PY = 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe'          # Python 3：出 DAE
$PY27 = 'C:\Python27\ArcGIS10.8\python.exe'                         # ArcGIS 10.8 的 32 位 Python 2.7 + ArcPy

& $PY pipeline\build_arcgis_atlas.py                                # 烘焙染色/实心叶片贴图 → arcgis\atlas.png
& $PY pipeline\arcgis_export.py --out arcgis\_work_zones --zone 0 --atlas arcgis\atlas.png   # 0..24 共 25 次；轨迹：25 个 3×3 区 DAE，约 1.7 GB 临时文件
& $PY27 pipeline\arcgis_import_zones.py arcgis\Qionghua_ArcScene10.8.gdb arcgis\_work_zones\dae   # 每区一次导入；32 位进程长跑可能不稳，可按区分进程导入
& $PY27 pipeline\arcgis_finalize.py                                 # 校验、写 .lyr、zones_check.json
& $PY pipeline\make_arcgis_guide.py                                 # zones_index.csv + zones_guide.png
```

`arcgis_export.py` 默认从 `E:\mcbuild\ImperialGarden\.local\site29.npy` 读体素快照，使用 `data/compiled_quads.pkl` 里已烘焙的方块模型四边形；各区的 `bounds_blocks_z/x`、层四边数、顶点数写在 `_work_zones/zone*.json`。`_work_zones/`、`zones_work/`、测试样片等中间目录已清理，不在交付内。

## 已做与未做

- 已做：25 个要素类逐一由 ArcPy 10.8 读回几何范围、要素数与空间参考；对修复版样片 `t00_14`（含水）和 `t07_07` 做导入 → `MultipatchToCollada` 回读，UV 不再折叠（如 t00_14 从旧版 4 个唯一 UV 恢复为 8 个、t07_07 保留 274 个唯一 UV），水体水纹块在水贴图区；最终 GDB 全部区按新版 DAE 重新导入并重跑范围校验；`.lyr` 全部按最终 GDB 重新生成。
- 说明：本轮没有对 ArcScene 窗口做最终屏幕截图（ArcScene 的桌面 UI 自动化不可用），以 ArcPy 回读 UV/材质/贴图打包与几何范围代替；首次在 ArcScene 打开 `zone01_02` 或 `zone02_02` 即可直接查看。若贴图仍异常，先确认关闭旧窗口后打开的是本目录最新 GDB（可通过文件时间或 `zones_check.json` 判断）。
