# 單車服務工具 (`web-bike-toolkit`)

整合單車選購、傳動齒比分析與 Bike Fitting 工具的純靜態網頁工具箱（100% 離線原生前端，支援 `main` 分支直接部署 GitHub Pages）。

## 包含工具模組

- **總覽入口**（`index.html`）：集中顯示本機工作台記憶狀態（Fit 目標、齒比對比方案、調整清單進度）與跨模組快捷導覽。
- **折疊車全景指南**（`folding-guide/index.html`，整編自 `web-folding-bike-guide`）：
  - 台灣市場 109 大車系平台資料庫、6 軸客觀物理雷達圖、價格／重量金字塔、後車廂 3D 模擬、選車精靈與 18 間名店目錄。
  - 支援直接將單車輪徑／傳動配置帶入進階齒比分析器。
- **變速系統多維度幾何分析工具**（`gear-calc/index.html`，整編並升級自 `web-bike-gear-calc`）：
  - 3 組傳動並排對比、5 種 Y 軸視角（齒比 / 時速 / 踩踏壓力指數 / 巡航 RPM / Gear Inches）、貪婪／全局最平順換檔路徑與相鄰檔位跳動分析。
  - 新增 8"～700C 小徑輪徑預設、可選內變速花鼓（BWR / Sturmey Archer / Alfine / Rohloff）與本地封裝 `Chart.js`。
- **Fitting 大全**（`fitting/`）：
  - `fitting/index.html`（彎把 Fit 計算機）：推算座墊高、目標 Reach／Stack、龍頭與墊圈解算，並提供曲柄建議連動齒比分析。
  - `fitting/principles.html`（Fit 心法）：平把／彎把切換、調整清單進度追蹤、症狀排錯與座墊前後等效座高換算。
  - `fitting/geometry.html`（車架幾何圖鑑與比對器）：13 項互動 SVG 圖解與名詞檢索，可一鍵匯入 Fit 計算機目標驗算候選車架。

## 開發與建置

```bash
# 重新組裝所有頁面（輸出至根目錄 index.html, folding-guide/, gear-calc/, fitting/）
python3 scripts/build_all.py

# 資料真實性與結構校驗
python3 apps/folding-guide/scripts/validate_data.py

# 全套自動化驗收測試
node tests/verify_full_suite.js
```
