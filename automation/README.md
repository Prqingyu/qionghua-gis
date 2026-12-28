# 存档自动同步

每次 `E:\mcbuild\ImperialGarden` 出现新的完整 Qionghua 快照（`.local/siteN.npy` 与 `outputs/TianqueN/audit.json` 同时存在），本目录的流水线自动重建并发布三套成果：

1. 单色设计图 L-01（含等高线 GeoJSON）与 L-02（四处主建筑屋顶/主层平面）；
2. `https://prqingyu.github.io/qionghua-atlas/` 互动二维图志（map/plan/buildings/names/index）；
3. `https://prqingyu.github.io/qionghua-gis/` Cesium 三维站点（所有 GLB、atlas、world_meta、viewer、建筑索引与图纸入口）。

## 日常运行

- Windows 计划任务 **`Qionghua Auto Sync`** 每 5 分钟调用一次 `automation\run_sync.cmd`；没有新版本时几秒内退出并记录 `no newer complete snapshot; skip`。
- 新版本出现后：自动识别最新 `TianqueN`（按版本号，而不是修改时间），重建、提交本地仓库，再通过 GitHub Git Data API 推送三个线上仓库。网络不稳定时每个请求会重试；成功后才把 `last_version` 写入 `automation/state.json`。失败则下一轮继续重试，不会把半成品标记为完成。
- 状态与日志：`automation/state.json`、`automation/logs/sync.log`、`automation/logs/sync_task.log`。
- 手动立即检查/强制重建：

```powershell
& 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe' 'automation\sync_latest.py' --check
& 'E:\mcbuild\ImperialGarden\.venv\Scripts\python.exe' 'automation\sync_latest.py' --force
```

- 查看/暂停任务：

```powershell
schtasks /Query /TN "Qionghua Auto Sync" /V /FO LIST
schtasks /Change /TN "Qionghua Auto Sync" /DISABLE
schtasks /Change /TN "Qionghua Auto Sync" /ENABLE
```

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
- GitHub 认证由本机 `gh auth token` 提供；计划任务以当前 Windows 用户运行。
