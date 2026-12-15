# `web-bike-toolkit` 開發與維護心法（Agent Playbook）

本文件沉澱 `web-bike-toolkit` 專案建立、模組整併、GPX／地圖研發與驗收過程中所確立的架構邊界、設計共識與除錯避坑指南，供後續協作的 AI Agent 與開發者直接遵循。

---

## 1. 專案定位與建置拓撲

- **部署架構**：純靜態多模組單車服務網站，直接以 `main` 分支根目錄部署於 GitHub Pages（子路徑 `/web-bike-toolkit/`，含 `.nojekyll`）。
- **建置方式**：由零外部套件的 Python 標準庫腳本 `scripts/build_all.py` 組裝 `shared/`、`apps/` 與預處理產物，輸出至根目錄發布頁：
  - `apps/portal/index.html` → `index.html`（總覽入口）
  - `apps/folding-guide/` → `folding-guide/index.html`（折疊車全景指南，109 車系）
  - `apps/gear-calc/index.html` → `gear-calc/index.html`（變速幾何與齒比分析）
  - `apps/fitting/` → `fitting/{index,principles,geometry}.html`（Fitting 大全 3 子頁）
  - `apps/maintenance/index.html` → `maintenance/index.html`（硬體維護 SOP 與相容指南）
  - `apps/routes/` → `routes/index.html`、`routes/<ID>/index.html`、`routes/generated/<ID>.{geo.js,light.gpx}`
- **硬性建築邊界**：
  - **禁止編輯產出頁代替原始碼**：所有修改一律從 `apps/`、`shared/`、`scripts/` 下手，再執行 `scripts/build_all.py` 重新產生根目錄檔案。
  - **禁止引入前端編譯鏈**：維持原生 Vanilla HTML/CSS/JS 與 Python stdlib 建置流程，不引入 Vite / Webpack / Rollup / React / Vue。

---

## 2. 「筆記庫 vs 網站」分工與隱私鐵律

1. **知識定位分離**：
   - `web-bike-toolkit` 承載**通用、客觀、可公開分享的工具與標準**：選車資料庫、齒比分析計算、Bike Fitting 公式與幾何圖鑑、零件相容規範與維護 SOP、公共騎乘路線指南。
   - 個人筆記庫（Obsidian `Note/`）僅保留**個人車庫資產、私人保養／採購紀錄與個人生理實測數據**；不應將私人清單搬上網站，也不應把工具計算器留於筆記。
2. **絕對隱私約束**：
   - 公開頁面、JSON、GPX 與幾何資料**嚴禁包含任何私人住址、門牌或私人起訖點**（由 `tests/verify_full_suite.js` 檢查攔截）。
   - 所有公開 GPX 一律先經 `scripts/gpx_ingest.py` 清洗，產出剝除 `<time>` 與個人 metadata 的 `.light.gpx`。
   - 嚴禁在前端保存任何秘密 API Key 或 OAuth `client_secret`（因此不串接需 `client_secret` 的交通部 TDX API）。

---

## 3. UI 視覺系統與全站導覽共識

- **共用視覺殼層**：全站樣式與頂部導覽分別定義於 `shared/theme.css` 與 `shared/nav.html`，由 `scripts/build_all.py` 的 `render_shell()` 統一注入並計算相對路徑 `__ROOT__`。
- **全幅流式多欄排版**：深色系主視覺（`--wbt-bg-base: #0b0f17`），桌面寬螢幕採寬版自適應容器與多欄 Grid，避免單欄窄框造成左右過寬黑邊。
- **「1 + 1 + (1+1+1) + 1 + 1」導覽分組**：
  - `🏠 總覽` ｜ `1 📦 折疊車指南` ｜ `2 ⚙️ 齒比分析` ｜ `3 📐 Fitting（計算機 / 心法 / 幾何）`（使用 `.wbt-tool-group` 收斂成同一工具群組）｜ `4 🔧 維護保養` ｜ `5 🗺️ 騎乘路線`。
- **跨模組狀態橋接**：共用輪徑預設、內變速花鼓比例與 `localStorage` / Query Parameter 讀寫集中維護於 `shared/bike_specs.js`（透過 `window.WBT` 暴露）。

---

## 4. 完全離線相容與零外部 CDN 原則

- **本地 Vendor 化**：第三方前端套件必須完整封裝於 `assets/vendor/`：
  - `assets/vendor/chart.umd.min.js`（Chart.js）
  - `assets/vendor/leaflet/`（Leaflet 1.9.4 JS/CSS 與 `images/*.png` 完整圖檔，避免自託管 404）
- **嚴禁外部 CDN**：`verify_full_suite.js` 會嚴格掃描並阻擋 `cdn.jsdelivr.net`、`unpkg.com`、`fonts.googleapis.com`、`claude.ai/artifact` 以及任何未替換的 `__PLACEHOLDER__`。
- **`file://` 離線可讀**：詳情地理資料不以 `fetch()` 讀取 JSON（本機 `file://` 會觸發 CORS 阻擋），而是打包成 `generated/<ID>.geo.js` 掛載於 `window.__WBT_GEO[id]`，透過 `<script>` 載入。

---

## 5. 各模組維護要點與避坑清單（Graveyard 教訓）

### A. 折疊車指南（`apps/folding-guide/`）
- **109 車系資料庫嚴格契約**：所有規格受 `apps/folding-guide/scripts/validate_data.py`（Rule 0 ID 連續性＋Tier 1 物理數學邊界＋Tier 2 市場通路邏輯＋Tier 3 客觀計分 Rubric）檢核，禁止未經查證的參數猜測或隨意刪除既有車系 ID。

### B. 齒比、Fitting 與維護保養（`apps/gear-calc/`, `apps/fitting/`, `apps/maintenance/`）
- **跨站實務校驗清單**：
  - `fitting/` 含坐骨寬度（`+20～25 mm`）、腳跟快檢法、現代短曲柄指南、等長／等距座標換算等查證共識。
  - `maintenance/` 嚴格區分 `Sensah Ignite`（2x9）與 `Sensah Empire`（11/12s）、`SRAM DUB` 與 `Shimano Hollowtech II` 曲柄扭力與機構差異、碳纖維止滑劑 vs 黃油使用邊界。

### C. 公共路線與 GPX／地圖管線（`apps/routes/` & `scripts/gpx_ingest.py`）
1. **圖資與 Referrer 陷阱**：
   - 使用台灣國土測繪 `NLSC WMTS`（`EMAP5`、`EMAP01`）與 `CyclOSM` 作為 Leaflet 圖層（設定於 `apps/routes/data/basemaps.json`），所有路線頁必須宣告 `<meta name="referrer" content="strict-origin-when-cross-origin">`（不可設 `no-referrer`，否則 CyclOSM / OSM 會回傳 `403`）。
   - **NLSC WMTS 座標順序為 `{z}/{y}/{x}`**（row `y` 在前），與 OSM/CyclOSM 的 `{z}/{x}/{y}` 相反，切勿混用。
   - **已永久否決之圖源**：`basemaps.cartocdn.com`（匿名會被印 `API KEY REQUIRED` 浮水印）、`OpenTopoMap`（受限且舊圖資）、瀏覽器端即時呼叫 `Open-Elevation` API（限速且頻繁逾時）。
2. **卡片底圖縮圖精確對齊（`build_thumb_svg`）**：
   - 卡片輪廓縮圖不能只畫純色背景上的孤立線條；須以 `latlon_to_mercator_px` 計算 Web Mercator 座標，由 `z=15` 向下選取滿足 `scale >= 0.55` 的最高整數 zoom（不可使用 `s <= 1.05` 條件，否則會選到最深層產生數百張圖磚），將 `EMAP01` `<img>` 圖磚以百分比定位疊在 SVG 軌跡後方，確保響應式縮放時軌跡與道路完全貼合。
3. **高程去噪與無方向性統一坡度（Direction-Agnostic Slope）**：
   - GPX 解析清理僅濾除重複點（`< 1 m`）與來回折返異常尖刺，不可單純因相鄰點距離 `> 200 m` 就丟點（如 Komoot 規劃路線在直線段常見大間距節點）。
   - 重採樣 10 m → `median(5)` + `Gaussian(4.5)` 平滑 → 遲滯門檻 `5 m` 計爬升/下降 → `150 m` 視窗坡度 → 合併 `< 0.2 km` 微小片段。
   - **統一坡度絕對值標記（無「下坡」分類）**：因公開路線無法預判騎士從哪一端起騎，坡度分級與 `profile.bins`、`maxGradePct`、懸停讀數一律採 **`abs(grade)`**（6 級：`平路 <1%` / `緩坡 1–3%` / `中緩坡 3–6%` / `陡坡 6–9%` / `硬坡 9–12%` / `極陡 12%+`），嚴禁出現 `down`（「下坡」）分類或正負號方向誤導。
4. **單一詳情頁與全螢幕地圖＋橫列坡度聯動**：
   - `routes/index.html` 僅負責卡片預覽與篩選（透過 `sessionStorage` 記住篩選與捲動位置，相容 `#ID` 導向），點擊卡片直接進入獨立詳情頁 `routes/<ID>/index.html`；不重複維護列表彈窗，也不連向 `gear-calc`（避免覆寫使用者已儲存的齒比設定）。
   - `routes/<ID>/index.html` 載入本地 Leaflet 地圖、6 級坡度圖例（`.rd-grade-legend`）與橫列坡度剖面 `#detailEleSvgHost`，提供「⛶ 放大全畫面」（`.rd-fullscreen` 暫時隱藏其他資訊卡與導覽列，只留全幅地圖＋坡度剖析）與 `Esc` 還原；滑鼠於坡度條移動時透過 `binarySearchDist` 同步更新讀數與軌道 `hoverMarker`。
5. **新增路線標準步驟**：
   1. 放入無私人住址的公開路線 `apps/routes/gpx/<ID>.gpx`。
   2. 在 `apps/routes/data/routes_data.json` 新增對應物件（含 `source`、`license`、`surfaces` 占比加總 `100%`）。
   3. 執行 `python3 scripts/gpx_ingest.py` 產生 `apps/routes/generated/<ID>.*`（若人工 `distanceKm` 與 GPX 計算差異 `> 10%`，`build_all.py` 會主動報錯攔截）。
   4. 執行建置與完整測試。

---

## 6. 修改後的強制驗收關卡（Definition of Done）

每次變動結束、提交 Git 前，必須依序執行並確認全部通過：

```bash
# 1. （若有新增或更新 GPX）離線前處理路線幾何、統計與乾淨 GPX
python3 scripts/gpx_ingest.py

# 2. 重新組裝全站 9 個發布頁面與資源
python3 scripts/build_all.py

# 3. 109 車系資料庫物理／通路／評分規則校驗（目標：0 Violations）
python3 apps/folding-guide/scripts/validate_data.py

# 4. Node VM 全站 38 項深度自動化驗收測試（目標：ALL 38 PASS）
node tests/verify_full_suite.js
```
