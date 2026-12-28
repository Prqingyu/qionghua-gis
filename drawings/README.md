# 琼华宫 Qionghua45 · 单色园林设计图（修订版）

作者署名：**Prqingyu**。绘图只读 `E:\mcbuild\ImperialGarden` 的 Qionghua45 源数据，不改存档、方块或工程。本目录含两张 A1 横幅图纸：L-01 单色园林总平面（叠加等高线），L-02 四处主建筑的屋顶层与主层对照平面。

## 交付文件

| 文件 | 内容 |
|---|---|
| [Prqingyu_琼华宫45_单色园林设计图.png](Prqingyu_琼华宫45_单色园林设计图.png) | L-01 总平面，A1 横幅 841 × 594 mm，220 dpi，7284 × 5144 px |
| [Prqingyu_琼华宫45_单色园林设计图.pdf](Prqingyu_琼华宫45_单色园林设计图.pdf) | L-01 同版 PDF，比例 1:2000，叠加 5 m 等高线 |
| [Prqingyu_琼华宫45_主建筑屋顶层与主层平面.png](Prqingyu_琼华宫45_主建筑屋顶层与主层平面.png) | L-02 主建筑层平面，A1 横幅，220 dpi，1:500 |
| [Prqingyu_琼华宫45_主建筑屋顶层与主层平面.pdf](Prqingyu_琼华宫45_主建筑屋顶层与主层平面.pdf) | L-02 同版 PDF |
| [Qionghua45_contours.geojson](Qionghua45_contours.geojson) | L-01 叠加的等高线：43 个高程级别有几何（−60–150 m，每 5 m 一级），25 m 计曲线；局部坐标 `E = MC x + 456`、`N = 456 − MC z`（m），高程 `H = Minecraft Y`（m） |
| [make_qionghua36_monochrome_plan.py](make_qionghua36_monochrome_plan.py) | L-01 可重跑脚本 |
| [make_qionghua36_main_hall_details.py](make_qionghua36_main_hall_details.py) | L-02 可重跑脚本 |

## 本次修订：表面采样与主建筑分层

**L-01 水上栈桥、灯列与屋顶附着件的采样已改正。**

- 旧做法把“任何深度出现 water”的列都判成水体，所以凡桥面下原本是水的列都被水体掩膜吃掉，只剩桥灯、栏杆这些柱子还能显示成离散的小块，图面上就是水上的一串灯点。现在 **water 只表示采样到的顶层表面是水**，桥面下的水不再反向覆盖桥面。
- 采样顶层前先跳过**薄附着件**：灯笼、锁链、萤石、蛙明灯、海晶灯、信标、蜡烛、栅栏、墙、活板门、地毯、压力板、花草、睡莲等。这样灯列不再打断桥面，水上栈桥可以连续绘出；屋脊上的萤石、灯笼等也回到下面连续瓦面的表达。
- 顶层实体分类仍是：建筑/硬质平台（斜线）、水体（横线）、植被（点纹）、自然地表（纸面 + 等高线）。树冠圆仍取植被掩膜的距离变换局部极大值，修订后为 **1,712** 个。

**L-02 四处主建筑同时采样屋顶层与主层。**

- 以 Qionghua45 `audit.json` 的 `roofs` 四条记录绘制四处主建筑：01 金水门、02 承天门、05 太仪殿、08 丹霄殿。每处左为**屋顶层**、右为**主层**，同为 1:500、上北下南。
- 屋顶层：取顶层可见实体表面（同样跳过灯、链、栏杆等），绘瓦面、檐口、桥面与周边。
- 主层：**楼面**取建筑 `position` 的 `y`（按石、木、水院、锦毯的材料语义作浅纹样）；**墙柱剖切**取 `y + 4 m`，保留木石结构、柱列与固定隔墙，剔除灯具、植物、挂饰和水/玻璃。局部层高和檐口都写在每行左栏。
- 屋顶平面上的虚线 = 主层外轮廓投影；主层平面上的虚线 = 檐口范围投影。黑实填充 = 主层剖切柱墙；屋顶斜线 = 屋面/平台。主建筑之外的 52 处建筑仍在 L-01 索引中。

## L-01 图面读法

- **比例与图幅**：A1 横幅 841 × 594 mm；主图 456 × 456 mm 对应 912 × 912 m，比例 **1:2000**；上北下南，X 向东、Z 向南，图边注记 E/N 为局部设计坐标（m）。
- **单色墨线语言**：交叉斜线 = 建筑、屋顶与硬质平台；细横线 = 水体；浅点纹 = 植被与地被；点网纹（浅底 + 小点阵）= 道路与铺装；空心圆 = 树冠；带编号圆圈 = 83 处建筑，对应右侧三栏建筑索引（名称和原 MC x/z）。北箭头、图例、比例尺、图签齐全。
- **道路层不再靠定高切片推断**：直接读取存档设计审计中的 `routes`、`villagePaths`、`frontierPaths`、`saddlePaths`、`mountainLanes`、`westWalk` 路径点，保留每个 (x,z) 的最高真实 Y；再与逐列最高可见表面的数组行 Y 对照，只把高差在 −1…3 格内的露天路段画进平面图。台阶、桥面和爬坡道因此可以随高度变化连续显示；被屋顶、回廊或树冠真正的覆盖的下穿路段不会被错误地画到屋面上。Qionghua45 共 13,430 个路径列，其中 8,729 列在顶层可见。
- **等高线**：由 Qionghua45 可见地表（地面、铺装顶层等自然/石质顶层方块）的最高方块高程平滑而来，Gaussian σ = 3.5 m；细线首曲线每 5 m，粗线计曲线每 25 m 注记高程。水面处按顶层水面掩膜断开。图签高程基准为 `H = Minecraft Y（m）`，与 `Qionghua45_contours.geojson` 的 `elevation_m` 一致。
- **数据有几何的计曲线**为 −50…150 m 共 9 个高程级别。高程范围 −61–168 m（平滑后 −60.65–151.94 m），绘制级别 −60–160 m，其中 −60–150 m 共 43 个级别有几何。卷四十五把高程从旧的“数组行号”改为真实世界高程（数组行号减 63），因此负值为地下/低处的世界 Y。

## 数据来源与做法

- 源数组：`E:\mcbuild\ImperialGarden\.local\site45.npy`（260 × 912 × 912 的 uint8 调色板索引；Qionghua45，parent 35）。
- 目录与名称：`outputs/Tianque45/audit.json`（83 处建筑、`roofs`、267 条调色板）；绘图脚本用 `automation/qsave.py` 统一补齐前 11 处公开名称及村舍的展示尺寸。模型现在包含 320 层的深度与多处新增内容。
- 顶层分类（912 × 912）：水体 = 顶层 `water`；植被 = 顶层树叶/原木/花草/藤蔓等；建筑与硬质平台 = 其余人工方块；自然地表 = 苔藓、草方块、石头、凝灰岩、安山岩、石砖铺装等。平面是语义简化，不是逐块真实纹理。
- 地形：顶层自然地表/石质铺装高程；水面列用最近陆地高程填补后做高斯平滑，绘图时按水面掩膜断开。树冠圆半径按冠幅距离缩放（2.6–5.8 m），只表示林冠密度，不是逐株实测。
- 使用 Python（本机 `E:\mcbuild\ImperialGarden\.venv`）：NumPy、SciPy、OpenCV、Matplotlib、Pillow。重跑命令：

  ```powershell
  & 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe' `
    'C:\Users\sango\Documents\deepseek-harness\default-workspace\GIS-ImperialGarden\drawings\make_qionghua36_monochrome_plan.py'
  & 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe' `
    'C:\Users\sango\Documents\deepseek-harness\default-workspace\GIS-ImperialGarden\drawings\make_qionghua36_main_hall_details.py'
  ```

## 说明和限制

- L-01 等高线是为单色总平面设计表达从体素地表提取并平滑的示意地形，不是测绘等高线或施工依据。
- L-02 主层平面采用 `position` 为楼面、`position + 4 m` 为剖切高度；屋顶层看顶层瓦面，主层看楼面纹样与墙柱剖切，两个平面表达不同深度，不互相替代。主层地面纹样是材料语义图例，不是逐块家具布置。
- 山顶屋顶、山腹内部洞室、地下泉庭不在 L-01 等高线上表示（山腹空间见 `https://prqingyu.github.io/qionghua-atlas/` 的“山腹/剖面”交互页）。`atlas29` 的正式 `plan.png/map.png` 已同步为 Qionghua45；本目录是另行绘制的单色设计图，与彩色总平面的配色/图例不同。
