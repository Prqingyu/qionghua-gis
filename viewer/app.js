/* ImperialGarden · Qionghua — CesiumJS viewer (data-driven HUD) */
(function () {
  'use strict';

  const $ = (s) => document.querySelector(s);
  const loader = $('#loader'), bar = $('#bar-fill'), msg = $('#loader-msg');
  let TOTAL_TILES = 225;
  let worldStats = null, atlasInfo = null;
  let viewer, tileset, anchor, enuMatrix;
  let buildings = [], labelEntities = [], activeBuilding = null;
  let gridEntities = [], gridVisible = true, indexOpen = false;
  let loadedTiles = 0, done = false;

  const HOME = { east: 456, north: 440, up: 78, heading: 0, pitch: -34, range: 1180 };

  const boot = async () => {
    let meta, georef;
    const optionalJson = async (url) => { try { const r = await fetch(url); return r.ok ? await r.json() : null; } catch (_) { return null; } };
    try {
      [meta, georef, worldStats, atlasInfo] = await Promise.all([
        fetch('../data/world_meta.json').then(r => { if (!r.ok) throw new Error('world_meta ' + r.status); return r.json(); }),
        fetch('../data/georef.json').then(r => { if (!r.ok) throw new Error('georef ' + r.status); return r.json(); }),
        optionalJson('../data/build_stats.json'),
        optionalJson('../data/atlas_index.json'),
      ]);
    } catch (err) {
      fail('读取场景元数据失败：' + err.message);
      return;
    }
    buildings = meta.buildings || [];
    if (worldStats && worldStats.tiles) TOTAL_TILES = worldStats.tiles;
    applyWorldHud(meta);
    anchor = { lat: georef.latitude_deg, lon: georef.longitude_deg, height: georef.height_m };
    if (!window.Cesium) { fail('CesiumJS 未能载入。'); return; }

    try {
      initViewer();
    } catch (err) {
      console.error(err); fail('WebGL / Cesium 初始化失败：' + err.message); return;
    }

    // silhouettes/sky: keep the scene dark and focused on the model
    const scene = viewer.scene;
    scene.globe.baseColor = Cesium.Color.fromCssColorString('#0b1319');
    scene.backgroundColor = Cesium.Color.fromCssColorString('#060a0e');
    if (scene.skyAtmosphere) scene.skyAtmosphere.show = false;
    if (scene.skyBox) scene.skyBox.show = false;
    if (scene.sun) scene.sun.show = false;
    if (scene.moon) scene.moon.show = false;
    scene.fog.enabled = false;
    scene.globe.showGroundAtmosphere = false;
    scene.globe.enableLighting = false;
    scene.globe.depthTestAgainstTerrain = true;
    scene.highDynamicRange = false;
    if (scene.postProcessStages && scene.postProcessStages.fxaa) scene.postProcessStages.fxaa.enabled = true;

    enuMatrix = Cesium.Transforms.eastNorthUpToFixedFrame(Cesium.Cartesian3.fromDegrees(anchor.lon, anchor.lat, anchor.height));

    buildGrid();
    buildLabels();
    bindUi();
    setHome(0);

    try {
      tileset = await Cesium.Cesium3DTileset.fromUrl('../tileset.json', {
        maximumScreenSpaceError: 1,
        skipLevelOfDetail: false,
        dynamicScreenSpaceError: false,
        cullWithChildrenBounds: false,
        preloadWhenHidden: false,
      });
      tileset.tileLoad.addEventListener(() => {
        loadedTiles++;
        updateLoader();
      });
      tileset.tileFailed.addEventListener((e) => {
        console.warn('3D Tiles tile failed', e && e.url, e && e.message);
      });
      tileset.allTilesLoaded.addEventListener(() => finishLoading());
      viewer.scene.primitives.add(tileset);
      window.__GIS = { viewer, tileset, anchor, enuMatrix, localToWorld, meta };
      updateLoader();
      // safety: never trap the user behind the loader if a tile is slow or culled
      setTimeout(() => finishLoading(), 15000);
    } catch (err) {
      console.error(err);
      fail('3D Tiles 载入失败：' + err.message);
    }
  };

  function fail(text) {
    loader.classList.add('error');
    msg.textContent = text;
    bar.style.width = '100%';
    bar.style.background = '#b84a3a';
  }

  function applyWorldHud(meta) {
    const shape = (worldStats && worldStats.shape_yzx) || (meta && meta.array_shape_yzx) || [320, 912, 912];
    const nonair = (meta && meta.nonair) || 0;
    const paletteN = ((meta && meta.palette) || []).length;
    const worldName = (meta && meta.world) || 'Qionghua';
    const tri = (worldStats && worldStats.triangles) || 0;
    const n = buildings.length;
    const fmt = (x) => Number(x).toLocaleString('en-US');
    const set = (sel, text) => { const el = $(sel); if (el) el.textContent = text; };
    set('#brand-kicker', 'IMPERIALGARDEN · ' + String(worldName).toUpperCase());
    set('#loader-kicker', 'IMPERIALGARDEN · ' + String(worldName).toUpperCase());
    set('#stat-shape', `${shape[2]} × ${shape[1]} × ${shape[0]}`);
    set('#stat-nonair', nonair ? fmt(nonair) : '—');
    set('#stat-tri', tri ? fmt(tri) : '—');
    set('#stat-tiles', '／ ' + fmt(TOTAL_TILES));
    set('#stat-states', (paletteN ? paletteN - 1 : '—') + ' 种方块状态');
    set('#stat-textures', (atlasInfo && atlasInfo.textures ? Object.keys(atlasInfo.textures).length : '—') + ' 张贴图');
    set('#index-count', n + ' 处');
    set('#btn-index-count', String(n));
    set('#loader-foot', `${shape[2]} × ${shape[1]} × ${shape[0]} 体素 · ${tri ? fmt(tri) + ' 三角面 · ' : ''}原始精度`);
    const ver = (meta && meta.version) || String(worldName).replace(/\D/g, '');
    const l01 = $('#link-l01'), l02 = $('#link-l02');
    if (l01) l01.href = `../drawings/Prqingyu_琼华宫${ver}_单色园林设计图.pdf`;
    if (l02) l02.href = `../drawings/Prqingyu_琼华宫${ver}_主建筑屋顶层与主层平面.pdf`;
  }

  function initViewer() {
    viewer = new Cesium.Viewer('cesium', {
      baseLayer: false,
      baseLayerPicker: false,
      geocoder: false,
      homeButton: false,
      navigationHelpButton: false,
      sceneModePicker: false,
      animation: false,
      timeline: false,
      fullscreenButton: false,
      infoBox: false,
      selectionIndicator: false,
      shadows: false,
      shouldAnimate: false,
      scene3DOnly: true,
      skyBox: false,
      skyAtmosphere: false,
      requestRenderMode: false,
      useBrowserRecommendedResolution: false,
      creditContainer: 'cesium-credit',
      contextOptions: { webgl: { alpha: false, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: true } },
    });
    const c = viewer.scene.screenSpaceCameraController;
    c.minimumZoomDistance = 2.5;
    c.maximumZoomDistance = 5000;
    c.enableCollisionDetection = false;
    c.inertiaZoom = 0.55;
    c.inertiaSpin = 0.72;
    c.inertiaTranslate = 0.72;
  }

  // local ENU metres (E east, N north, U up) → ECEF world
  function localToWorld(e, n, u, result) {
    return Cesium.Matrix4.multiplyByPoint(enuMatrix, new Cesium.Cartesian3(e, n, u), result || new Cesium.Cartesian3());
  }
  // world metres (MC x east, y up, z south; save-array index space) → local ENU
  function worldToLocal(x, y, z) {
    return { east: x + 456, north: 456 - z, up: y + 64 };
  }

  function setHome(duration) {
    const target = localToWorld(HOME.east, HOME.north, HOME.up);
    const hpr = new Cesium.HeadingPitchRange(Cesium.Math.toRadians(HOME.heading), Cesium.Math.toRadians(HOME.pitch), HOME.range);
    if (duration > 0) {
      viewer.camera.flyToBoundingSphere(new Cesium.BoundingSphere(target, 1), { offset: hpr, duration: duration, complete: () => {}, cancel: () => {} });
    } else {
      viewer.camera.lookAt(target, hpr);
      viewer.camera.lookAtTransform(Cesium.Matrix4.IDENTITY);
    }
    clearActiveBuilding();
  }

  function buildGrid() {
    // 100 m survey grid on the virtual ellipsoid base, drawn under the voxel massif
    const col = new Cesium.Color(0.43, 0.72, 0.72, 0.17);
    const colBold = new Cesium.Color(0.43, 0.72, 0.72, 0.30);
    for (let m = -100; m <= 1000; m += 100) {
      const bold = (m === 0 || m === 900 || m === 1000);
      for (const [a, b] of [[[m, -100], [m, 1000]], [[-100, m], [1000, m]]]) {
        const p1 = localToWorld(a[0], a[1], 0.35), p2 = localToWorld(b[0], b[1], 0.35);
        gridEntities.push(viewer.entities.add({
          polyline: { positions: [p1, p2], width: 1, material: bold ? colBold : col, arcType: Cesium.ArcType.NONE },
        }));
      }
    }
  }

  function buildingWorld(b) {
    const L = worldToLocal(b.position[0], b.position[1], b.position[2]);
    return { local: L, world: localToWorld(L.east, L.north, L.up) };
  }

  function buildLabels() {
    const fill = Cesium.Color.fromCssColorString('#ffe3a1');
    const bg = new Cesium.Color(0.035, 0.06, 0.08, 0.86);
    for (const b of buildings) {
      const L = worldToLocal(b.position[0], b.position[1], b.position[2]);
      const bsize = (b.size && b.size.length >= 2) ? b.size : [24, 22];
      const up = L.up + 26 + Math.min(22, Math.max(0, Math.max(bsize[0], bsize[1]) - 22) * 0.18);
      const pos = localToWorld(L.east, L.north, up);
      const label = viewer.entities.add({
        position: pos,
        show: false,
        label: {
          text: pad2(b.number) + ' · ' + b.name,
          font: '600 13px "Microsoft YaHei", "PingFang SC", sans-serif',
          fillColor: fill,
          showBackground: true,
          backgroundColor: bg,
          backgroundPadding: new Cesium.Cartesian2(7, 4),
          horizontalOrigin: Cesium.HorizontalOrigin.CENTER,
          verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
          scaleByDistance: new Cesium.NearFarScalar(250, 1.08, 1800, 0.82),
        },
      });
      labelEntities.push(label);
    }
  }

  function pad2(n) { return String(n).padStart(2, '0'); }

  function toggleLabels(show) { for (const e of labelEntities) e.show = show; }

  function buildIndexList() {
    const list = $('#building-list');
    list.innerHTML = '';
    for (const b of buildings) {
      const btn = document.createElement('button');
      btn.className = 'building';
      btn.dataset.no = String(b.number);
      btn.title = b.name + ' · 点击飞往';
      const no = document.createElement('span'); no.className = 'no'; no.textContent = pad2(b.number);
      const nm = document.createElement('span'); nm.className = 'nm'; nm.textContent = b.name;
      const pos = document.createElement('span'); pos.className = 'pos'; pos.textContent = b.position[0] + ', ' + b.position[2];
      btn.append(no, nm, pos);
      btn.addEventListener('click', () => flyToBuilding(b));
      list.appendChild(btn);
    }
  }

  function clearActiveBuilding() {
    activeBuilding = null;
    document.querySelectorAll('.building.active').forEach(el => el.classList.remove('active'));
  }

  function flyToBuilding(b) {
    clearActiveBuilding();
    activeBuilding = b.number;
    const el = document.querySelector('.building[data-no="' + b.number + '"]');
    if (el) el.classList.add('active');
    const L = worldToLocal(b.position[0], b.position[1], b.position[2]);
    const bsize = (b.size && b.size.length >= 2) ? b.size : [24, 22];
    const span = Math.max(bsize[0], bsize[1]);
    const levels = b.levels || 1;
    const target = localToWorld(L.east, L.north, L.up + Math.min(42, levels * 10 + span * 0.12));
    const radius = Math.max(16, span * 0.55);
    const range = Math.max(155, span * 3.1, levels * 38);
    const hpr = new Cesium.HeadingPitchRange(Cesium.Math.toRadians(14), Cesium.Math.toRadians(-40), range);
    viewer.camera.flyToBoundingSphere(new Cesium.BoundingSphere(target, radius), { offset: hpr, duration: 1.15 });
  }

  function setIndex(open) {
    indexOpen = open;
    const panel = $('#index-panel');
    panel.hidden = !open;
    $('#btn-index').classList.toggle('on', open);
    toggleLabels(open);
  }

  function setGrid(show) {
    gridVisible = show;
    for (const e of gridEntities) e.show = show;
    $('#btn-grid').classList.toggle('on', show);
    $('#btn-grid').setAttribute('aria-pressed', show ? 'true' : 'false');
  }

  function bindUi() {
    buildIndexList();
    $('#btn-home').addEventListener('click', () => { setIndex(false); setHome(1.05); });
    $('#btn-index').addEventListener('click', () => setIndex(!indexOpen));
    $('#btn-index-close').addEventListener('click', () => setIndex(false));
    $('#btn-grid').addEventListener('click', () => setGrid(!gridVisible));
    setGrid(true);
    window.addEventListener('keydown', (ev) => {
      if (ev.altKey || ev.ctrlKey || ev.metaKey) return;
      const k = ev.key.toLowerCase();
      if (k === 'h') { setIndex(false); setHome(0.9); }
      else if (k === 'b') setIndex(!indexOpen);
      else if (k === 'g') setGrid(!gridVisible);
      else if (k === 'escape') setIndex(false);
    });
  }

  function updateLoader() {
    const doneTiles = Math.min(loadedTiles, TOTAL_TILES);
    bar.style.width = Math.max(4, Math.round(doneTiles / TOTAL_TILES * 100)) + '%';
    msg.textContent = '3D TILES · ' + doneTiles + ' / ' + TOTAL_TILES + ' 瓦片';
  }

  function finishLoading() {
    if (done) return;
    done = true;
    loadedTiles = TOTAL_TILES;
    bar.style.width = '100%';
    msg.textContent = '3D TILES · ' + TOTAL_TILES + ' / ' + TOTAL_TILES + ' 瓦片';
    setTimeout(() => loader.classList.add('hidden'), 180);
  }

  // expose convenient hooks for automated checks
  window.__setHome = setHome;
  window.__GIStools = { setIndex, setGrid, flyToBuilding, buildings: () => buildings };

  boot();
})();
