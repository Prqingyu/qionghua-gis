# 存档重建流水线（按需手动）

本目录的流水线可按需重建并发布三套成果。它使用 `E:\mcbuild\ImperialGarden` 中最新的完整 Qionghua 快照（`.local/siteN.npy` 与 `outputs/TianqueN/audit.json` 同时存在）：

1. 单色设计图 L-01（含等高线 GeoJSON）与 L-02（四处主建筑屋顶/主层平面）；
2. `https://prqingyu.github.io/qionghua-atlas/` 互动二维图志（map/plan/buildings/names/index）；
3. `https://prqingyu.github.io/qionghua-gis/` Cesium 三维站点（所有 GLB、atlas、world_meta、viewer、建筑索引与图纸入口）。

## 运行方式

- 当前**没有安装任何计划任务或常驻监听**。原来的 `Qionghua Auto Sync` 计划任务已在 2026-12-29 按本人要求删除，不会再周期性弹窗；`run_sync.cmd` 也不再需要。
- 需要重建时手动运行：

```powershell
& 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe' 'automation\sync_latest.py' --check
& 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe' 'automation\sync_latest.py' --force
```

- 手动运行时会识别最新 `TianqueN`（按版本号，而不是修改时间），重建、提交本地仓库，再通过 GitHub Git Data API 推送三个线上仓库；成功后把 `last_version` 写入 `automation/state.json`。
- 状态与日志：`automation/state.json`、`automation/logs/sync.log`。

## 关键实现

- `qsave.py`：发现最新完整存档、归一化前 11 处公开名称、为缺少 size/style 的旧村舍补齐 viewer 视觉字段。
- `build_atlas_site.py`：直接生成 2736 × 2736 顶视图与 3900 × 3100 双栏 83 处索引正式图；把卷号、`?v=`、版本文字、建筑数、自动版本简介写入 `qionghua-atlas/index.html`。卷四十五首次运行还写入凌檐/港埠/药坊/神樱/峰林图录。
- `sync_latest.py`：按 `QionghuaN` 编排绘图脚本（L-01、L-02）、互动图志、三维构建（extract_meta → build_atlas → build_tiles → make_tileset → make_exports），同步 `_gh/qionghua-atlas`、`_gh/qionghua-gis`、`_gh/pages-site` 并提交发布。
- `publish_github.py`：通过 GitHub API 按 blob 上传有差异的文件、删除旧版本文件并更新 main/gh-pages；不依赖经常被重置的大 git push 连接。
- 当前首次同步：`Qionghua45`（2026-12-28）；之后 `state.json` 记住版本，无需改脚本。

## 本机环境

- 绘制与网格 Python：`E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe`
- 源工程只读根目录：`E:\mcbuild\ImperialGarden`
- 三个本地发布工作树：`_gh\qionghua-atlas`（main）、`_gh\qionghua-gis`（main）、`_gh\pages-site`（gh-pages）
- GitHub 认证由本机 `gh auth token` 提供。
