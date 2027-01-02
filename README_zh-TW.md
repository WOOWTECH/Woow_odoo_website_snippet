<div align="center">

<!-- Module Icon -->
<img src="docs/assets/woow_snippet_builder_icon.png" alt="WoOW 網站元件建構器" width="120"/>

# WoOW 網站元件建構器

### woow_snippet_builder

[![Odoo 18](https://img.shields.io/badge/Odoo-18.0-714B67?style=for-the-badge&logo=odoo&logoColor=white)](https://www.odoo.com/)
[![JavaScript ES6+](https://img.shields.io/badge/JavaScript-ES6+-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Chart.js](https://img.shields.io/badge/Chart.js-Integrated-FF6384?style=for-the-badge&logo=chartdotjs&logoColor=white)](https://www.chartjs.org/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![License: LGPL-3](https://img.shields.io/badge/License-LGPL--3-blue?style=for-the-badge)](https://www.gnu.org/licenses/lgpl-3.0)

**在 Odoo 18 網站編輯器中，用拖放的方式建立動態數據元件 — 完全不需要寫程式。**

[English](README.md) | **繁體中文**

</div>

---

## 導航

- [概述](#概述)
- [為什麼選擇此模組？](#為什麼選擇此模組)
- [功能特色](#功能特色)
- [系統架構](#系統架構)
- [檔案結構](#檔案結構)
- [功能截圖](#功能截圖)
- [安裝說明](#安裝說明)
- [設定指南](#設定指南)
- [安全機制](#安全機制)
- [API 參考](#api-參考)
- [授權條款](#授權條款)

---

## 概述

WoOW Snippet Builder 為 Odoo 18 網站提供 **4 種動態資料元件**，完美整合至網站編輯器的 BLOCKS（區塊）和 CUSTOMIZE（自訂）面板。網站編輯者可以直接在視覺化編輯器中拖放元件、選擇資料來源、調整顯示方式 — 全部透過圖形介面操作，完全不需要進入後台或撰寫任何程式碼。

模組的設計理念是「零後台操作」：所有元件的設定、資料對接、樣式切換，都在網站編輯器的右側面板完成。資料透過 JSON-RPC 端點即時載入，由控制器層的模型白名單確保安全性。

<p align="center">
  <img src="docs/screenshots/showcase_full.png" alt="WoOW Snippet Builder — 展示頁面完整截圖，涵蓋統計卡片、圖表、資料表格及動態內容等所有元件類型" width="720"/>
</p>
<p align="center"><em>展示頁面全覽 — 統計卡片、圖表、資料表格、動態內容同時呈現在單一頁面上</em></p>

---

## 為什麼選擇此模組？

| 比較項目 | 傳統做法 | WoOW Snippet Builder |
|----------|----------|---------------------|
| 在網站顯示 ERP 數據 | 需要開發客製報表 | 拖放元件即完成 |
| 修改顯示的資料 | 修改程式碼後重啟服務 | 在 CUSTOMIZE 面板切換選項 |
| 圖表視覺化 | 安裝第三方圖表模組 + 設定 | 內建 10 種圖表類型，選好就顯示 |
| 資料表格 | 開發 Controller + 模板 | 選模型 + 欄位，自動支援搜尋排序分頁 |
| 技術門檻 | 需要 Python/JS 開發經驗 | 網站編輯者即可操作 |
| 安全性 | 需自行處理權限 | 內建 28 個模型白名單 + XSS 防護 |
| 依賴項目 | 各種第三方模組 | 僅依賴 `website` 模組 |

---

## 功能特色

### 1. 動態內容（Dynamic Content）

擴展 Odoo 原生的 `s_dynamic_snippet` 系統，提供通用欄位映射機制，讓單一組 QWeb 模板能渲染任何模型的記錄。

**6 種版型模板：**

| 版型 | 說明 | 適合場景 |
|------|------|----------|
| **Card（卡片）** | 帶封面圖的方形卡片，每列 4 張 | 產品展示、團隊成員 |
| **List（清單）** | 左側圓形頭像 + 三行文字 | 聯絡人清單、簡潔列表 |
| **Hero Card（大圖卡片）** | 200px 封面圖 + 漸層遮罩文字 | 精選文章、活動焦點 |
| **Compact（精簡）** | 小圓頭像 + 堆疊標題副標 | 側邊欄、小空間 |
| **Table（表格）** | 三欄式平面表格 | 排行榜、簡單數據列表 |
| **Timeline（時間軸）** | 編號圓形 + 垂直排列的內容 | 歷程記錄、步驟說明 |

**核心特性：**
- 通用欄位映射：`field_0`、`field_1`、`field_2`、`image`
- 支援 `by_page_context` 過濾模式 — 讀取祖先元素的 `data-woow-ctx-*` 屬性
- 支援 `by_url_param` 過濾模式 — 讀取網址列 `woow_` 前綴參數
- 整合原生 Filter（過濾器）系統，相容現有的 `website.snippet.filter` 記錄

<p align="center">
  <img src="docs/screenshots/showcase_dynamic_content.png" alt="動態內容元件 — 卡片版型呈現聯絡人記錄，包含頭像圖片、姓名、電子郵件及城市欄位" width="720"/>
</p>
<p align="center"><em>動態內容 — 卡片版型，透過通用欄位映射顯示 res.partner 聯絡人資料</em></p>

<p align="center">
  <img src="docs/screenshots/demo_dynamic_content_cards.png" alt="動態內容卡片檢視 — 網格排列的聯絡人卡片，含個人頭像" width="720"/>
</p>
<p align="center"><em>卡片排列 — 聯絡人記錄以圖卡方式呈現，包含 field_0（姓名）、field_1（電子郵件）、field_2（城市）</em></p>

<p align="center">
  <img src="docs/screenshots/demo_dynamic_content_list.png" alt="動態內容清單檢視 — 精簡列式排列，含行內頭像縮圖" width="720"/>
</p>
<p align="center"><em>清單排列 — 相同資料以精簡列式呈現，附行內頭像</em></p>

---

### 2. 統計卡片（Stat Card）

聚合統計卡片，從任何白名單模型中計算數據並以醒目方式呈現。

**支援運算：**
- `count` — 計算記錄筆數
- `sum` — 欄位值加總
- `avg` — 欄位值平均
- `min` — 欄位最小值
- `max` — 欄位最大值
- `count_distinct` — 不重複值計數

**4 種渲染樣式：**

| 樣式 | 視覺效果 | 額外設定 |
|------|----------|----------|
| **Default（預設）** | 大數字 + 標籤文字 | 無 |
| **Progress（進度條）** | 大數字 + Bootstrap 進度條 + 百分比 | 需設定目標值 |
| **Trend（趨勢）** | 大數字 + 方向箭頭 + 變化量/百分比 | 需設定前期值 |
| **Threshold（閾值）** | 大數字 + 會變色的進度條（綠/黃/紅） | 需設定目標值和閾值 |

**其他特性：**
- 支援 Group By 分組，顯示明細列表
- RPC 端點：`/woow_snippet/stat`

<p align="center">
  <img src="docs/screenshots/showcase_hero.png" alt="統計卡片元件 — 主視覺橫幅搭配四種統計卡片：預設（計數）、進度條（42%）、趨勢（+20%）、閾值（警告 42%）" width="720"/>
</p>
<p align="center"><em>四種統計卡片樣式並排展示 — 預設、進度條、趨勢、閾值</em></p>

<p align="center">
  <img src="docs/screenshots/demo_stat_cards.png" alt="統計卡片展示 — KPI 數值卡片，顯示來自各種 Odoo 模型的計數及聚合數據" width="720"/>
</p>
<p align="center"><em>統計卡片展示 — 從 Odoo 模型即時聚合計算 KPI 數值</em></p>

---

### 3. 圖表（Chart）

整合 Chart.js 函式庫（使用 Odoo 內建版本，無外部 CDN 呼叫），提供完整的數據視覺化能力。

**10 種圖表類型：**

| 圖表類型 | 設定值 | 說明 |
|----------|--------|------|
| 長條圖 | `bar` | 垂直長條比較 |
| 折線圖 | `line` | 時間趨勢分析 |
| 圓餅圖 | `pie` | 佔比分析 |
| 甜甜圈圖 | `doughnut` | 現代佔比呈現 |
| 雷達圖 | `radar` | 多維度比較 |
| 極座標面積圖 | `polarArea` | 放射狀比較 |
| 水平長條圖 | `bar_horizontal` | 長名稱分類比較 |
| 堆疊長條圖 | `bar_stacked` | 分類 + 組成分析 |
| 儀表板 | `gauge` | 單一 KPI 達標顯示 |
| 漏斗圖 | `funnel` | 轉換流程視覺化 |

**其他特性：**
- 15 色調色盤，自動分配色彩
- 3 個配置建構器：標準圖表、儀表板、漏斗
- 支援多系列（Series Field）分組
- RPC 端點：`/woow_snippet/chart`

<p align="center">
  <img src="docs/screenshots/showcase_charts.png" alt="圖表元件 — 長條圖顯示各國聯絡人數量，圓餅圖以彩色扇形呈現相同資料" width="720"/>
</p>
<p align="center"><em>長條圖與圓餅圖 — 按國家分組的聯絡人數量，自動套用色彩調色盤</em></p>

<p align="center">
  <img src="docs/screenshots/showcase_charts_2.png" alt="更多圖表類型 — 雷達圖及其他視覺化類型，展示 Chart.js 整合的完整能力" width="720"/>
</p>
<p align="center"><em>更多圖表類型 — 雷達圖及其他由 Chart.js 驅動的視覺化圖表</em></p>

<p align="center">
  <img src="docs/screenshots/demo_charts.png" alt="圖表展示 — 四種圖表類型同時呈現：長條圖、甜甜圈圖、雷達圖、折線圖" width="720"/>
</p>
<p align="center"><em>多種圖表 — 長條圖、甜甜圈圖、雷達圖和折線圖即時渲染 Odoo 資料</em></p>

---

### 4. 資料表格（Data Table）

可分頁、可搜尋、可排序的動態資料表格，直接呈現模型記錄。

**核心功能：**
- **伺服器端搜尋** — 跨 char/text/html 欄位的 OR 模糊比對
- **防抖搜尋** — 300ms 延遲，避免連續按鍵觸發大量請求
- **欄位排序** — 點擊欄位標題切換升序/降序
- **分頁瀏覽** — 最多顯示 10 個頁碼，每頁 1~100 筆可調
- **XSS 防護** — 所有輸出值經過 HTML 轉義處理
- **自動填充** — 切換模型時自動帶入為該模型挑選的欄位

**RPC 端點：** `/woow_snippet/data_table`

<p align="center">
  <img src="docs/screenshots/showcase_data_table.png" alt="資料表格元件 — 分頁表格顯示 30 筆聯絡人中的第 1-10 筆，含姓名、電子郵件、城市欄位，附搜尋框與分頁控制" width="720"/>
</p>
<p align="center"><em>資料表格 — 可搜尋、可排序、可分頁的聯絡人表格（第 1 頁，共 3 頁，每頁 10 筆）</em></p>

<p align="center">
  <img src="docs/screenshots/demo_data_table.png" alt="資料表格展示 — 結構化記錄顯示，含欄位標題及列資料" width="720"/>
</p>
<p align="center"><em>資料表格展示 — 結構化表格檢視，支援排序及搜尋功能</em></p>

---

## 系統架構

```mermaid
graph TB
    subgraph 瀏覽器["前端（瀏覽器）"]
        Editor["網站編輯器<br/>BLOCKS + CUSTOMIZE 面板"]
        DynWidget["動態內容 Widget<br/>extends DynamicSnippet"]
        StatWidget["統計卡片 Widget"]
        ChartWidget["圖表 Widget<br/>+ Chart.js"]
        TableWidget["資料表格 Widget"]
    end

    subgraph 伺服器["後端（Odoo 伺服器）"]
        Controller["WoowSnippetController"]
        Whitelist["模型白名單<br/>28 個模型"]
        Filter["website.snippet.filter<br/>（繼承擴展）"]
        ORM["Odoo ORM<br/>sudo() 存取"]
    end

    subgraph 資料庫["PostgreSQL 資料庫"]
        Models["白名單模型資料<br/>res.partner, sale.order..."]
    end

    Editor -->|"設定屬性"| DynWidget
    Editor -->|"設定屬性"| StatWidget
    Editor -->|"設定屬性"| ChartWidget
    Editor -->|"設定屬性"| TableWidget

    DynWidget -->|"RPC /website/snippet/filters"| Filter
    StatWidget -->|"RPC /woow_snippet/stat"| Controller
    ChartWidget -->|"RPC /woow_snippet/chart"| Controller
    TableWidget -->|"RPC /woow_snippet/data_table"| Controller

    Controller -->|"驗證模型"| Whitelist
    Controller -->|"查詢資料"| ORM
    Filter -->|"sudo() 查詢"| ORM
    ORM -->|"SQL"| Models
```

```mermaid
sequenceDiagram
    participant 使用者 as 網站訪客
    participant 前端 as 前端 Widget
    participant 控制器 as WoowSnippetController
    participant 白名單 as 模型白名單
    participant ORM as Odoo ORM

    使用者->>前端: 載入頁面
    前端->>控制器: JSON-RPC 請求（含 model_name）
    控制器->>白名單: 驗證模型是否允許
    alt 模型不在白名單
        白名單-->>控制器: 拒絕（ValueError）
        控制器-->>前端: 錯誤回應
    else 模型已授權
        白名單-->>控制器: 通過
        控制器->>ORM: sudo().search / read_group
        ORM-->>控制器: 查詢結果
        控制器-->>前端: JSON 資料
        前端-->>使用者: 渲染元件
    end
```

---

## 檔案結構

```
woow_snippet_builder/
├── __init__.py                          # 匯入 controllers 和 models
├── __manifest__.py                      # 模組中繼資料、依賴、資源宣告
├── controllers/
│   ├── __init__.py                      # 匯入 main
│   └── main.py                          # 5 個 RPC 路由、模型白名單、Domain 解析
├── models/
│   ├── __init__.py                      # 匯入 website_snippet_filter
│   └── website_snippet_filter.py        # 繼承 website.snippet.filter，通用欄位映射
├── data/
│   └── woow_dynamic_filter_templates.xml # 6 個 QWeb 版型模板
├── demo/
│   └── woow_snippet_filter_demo.xml     # 示範 Filter 資料（Contacts + Companies，只在示範資料庫載入）
├── views/
│   └── snippets/
│       ├── snippets.xml                 # 註冊「WoOW Dynamic」群組 + 4 個元件
│       ├── s_woow_dynamic_content.xml   # 動態內容：HTML 結構 + CUSTOMIZE 選項
│       ├── s_woow_stat.xml              # 統計卡片：HTML 結構 + CUSTOMIZE 選項
│       ├── s_woow_chart.xml             # 圖表：HTML 結構 + CUSTOMIZE 選項
│       └── s_woow_data_table.xml        # 資料表格：HTML 結構 + CUSTOMIZE 選項
├── static/
│   └── src/
│       ├── img/snippets_thumbs/
│       │   ├── s_woow_chart.svg         # 圖表縮圖
│       │   ├── s_woow_data_table.svg    # 資料表格縮圖
│       │   ├── s_woow_dynamic_content.svg # 動態內容縮圖
│       │   └── s_woow_stat.svg          # 統計卡片縮圖
│       └── snippets/
│           ├── s_woow_dynamic_content/
│           │   ├── 000.js               # 前端 Widget（擴展 DynamicSnippet）
│           │   └── options.js           # 編輯器選項
│           ├── s_woow_stat/
│           │   ├── 000.js               # 前端 Widget（4 種樣式渲染）
│           │   └── options.js           # 編輯器選項（模型/欄位動態載入）
│           ├── s_woow_chart/
│           │   ├── 000.js               # 前端 Widget（Chart.js 整合）
│           │   └── options.js           # 編輯器選項（圖表類型/欄位選擇）
│           └── s_woow_data_table/
│               ├── 000.js               # 前端 Widget（分頁/搜尋/排序）
│               └── options.js           # 編輯器選項（自動填充欄位）

docs/
├── MANUAL_zh-TW.md                      # 中文使用教學手冊
├── LLM_KNOWLEDGE_BASE.md                # AI / LLM 技術知識庫
└── screenshots/                         # 本 README 引用的所有截圖
```

---

## 功能截圖

以下是 WoOW Snippet Builder 從安裝到前台呈現的完整視覺導覽。

### 展示頁面 — 完整總覽

展示頁面集中呈現所有四種元件類型在單一 Odoo 網頁上的協作效果。

<p align="center">
  <img src="docs/screenshots/showcase_full.png" alt="展示頁面完整截圖 — 涵蓋主視覺橫幅、統計卡片、圖表、資料表格及動態內容等所有元件" width="720"/>
</p>
<p align="center"><em>展示頁面全覽 — 所有元件類型在單一頁面上即時渲染資料</em></p>

### 主視覺區域與統計卡片

<p align="center">
  <img src="docs/screenshots/showcase_hero.png" alt="展示頁面主視覺區域 — 橫幅搭配四種統計卡片：預設計數、進度條 42%、趨勢 +20%、閾值警告" width="720"/>
</p>
<p align="center"><em>主視覺區域 — 橫幅搭配四種統計卡片樣式（預設、進度條、趨勢、閾值）</em></p>

<p align="center">
  <img src="docs/screenshots/demo_stat_cards.png" alt="統計卡片特寫 — 四張 KPI 卡片以不同聚合渲染樣式顯示" width="720"/>
</p>
<p align="center"><em>統計卡片特寫 — 帶有色彩編碼樣式的聚合 KPI 數值</em></p>

### 圖表

<p align="center">
  <img src="docs/screenshots/showcase_charts.png" alt="圖表區域 — 長條圖顯示各國聯絡人分佈，旁邊是相同資料的圓餅圖" width="720"/>
</p>
<p align="center"><em>長條圖與圓餅圖 — 按國家分組的聯絡人數量</em></p>

<p align="center">
  <img src="docs/screenshots/showcase_charts_2.png" alt="更多圖表區域 — 雷達圖及其他視覺化類型" width="720"/>
</p>
<p align="center"><em>雷達圖及更多圖表類型</em></p>

<p align="center">
  <img src="docs/screenshots/demo_charts.png" alt="圖表展示 — 四種圖表類型同時呈現：長條圖、甜甜圈圖、雷達圖、折線圖" width="720"/>
</p>
<p align="center"><em>多種圖表 — 長條圖、甜甜圈圖、雷達圖和折線圖即時渲染 Odoo 資料</em></p>

### 資料表格

<p align="center">
  <img src="docs/screenshots/showcase_data_table.png" alt="資料表格區域 — 分頁表格含搜尋框，顯示 30 筆記錄中的第 1-10 筆，含姓名、電子郵件、城市欄位" width="720"/>
</p>
<p align="center"><em>資料表格 — 可搜尋、可排序、可分頁（顯示第 1-10 筆，共 30 筆）</em></p>

<p align="center">
  <img src="docs/screenshots/demo_data_table.png" alt="資料表格展示 — 結構化記錄顯示，含欄位標題及列資料" width="720"/>
</p>
<p align="center"><em>資料表格展示 — 結構化表格檢視，支援排序及搜尋功能</em></p>

### 動態內容

<p align="center">
  <img src="docs/screenshots/showcase_dynamic_content.png" alt="動態內容區域 — 卡片版型呈現聯絡人記錄，使用通用欄位映射" width="720"/>
</p>
<p align="center"><em>動態內容 — 卡片版型，從 res.partner 載入聯絡人資料</em></p>

<p align="center">
  <img src="docs/screenshots/demo_dynamic_content_cards.png" alt="動態內容卡片檢視 — 網格排列的聯絡人卡片" width="720"/>
</p>
<p align="center"><em>卡片檢視 — 聯絡人記錄以圖卡方式排列</em></p>

<p align="center">
  <img src="docs/screenshots/demo_dynamic_content_list.png" alt="動態內容清單檢視 — 精簡列式排列，含行內頭像縮圖" width="720"/>
</p>
<p align="center"><em>清單檢視 — 相同資料以精簡列式呈現</em></p>

### 公開檢視（無需登入）

以下截圖展示未登入訪客所看到的展示頁面 — 所有元件均透過公開端點渲染。

<p align="center">
  <img src="docs/screenshots/public_showcase_top.png" alt="公開展示頁面頂部 — 未登入訪客看到的主視覺區域與統計卡片" width="720"/>
</p>
<p align="center"><em>公開檢視 — 展示頁面頂部（無需登入）</em></p>

<p align="center">
  <img src="docs/screenshots/demo_showcase_hero.png" alt="公開主視覺區域 — 匿名訪客可見的統計卡片與橫幅" width="720"/>
</p>
<p align="center"><em>公開主視覺區域 — 統計卡片呈現</em></p>

<p align="center">
  <img src="docs/screenshots/demo_showcase_dynamic_content.png" alt="公開動態內容 — 匿名訪客可見的聯絡人卡片" width="720"/>
</p>
<p align="center"><em>公開動態內容區域</em></p>

<p align="center">
  <img src="docs/screenshots/demo_showcase_top.png" alt="公開展示頁面頂部 — 公開訪客看到的頁面標題與導覽" width="720"/>
</p>
<p align="center"><em>公開展示頁面頂部區域</em></p>

### 展示頁面

<p align="center">
  <img src="docs/screenshots/snippet_demo_top.png" alt="展示頁面頂部 — 顯示初始元件區塊" width="720"/>
</p>
<p align="center"><em>展示頁面 — 頂部區域元件區塊</em></p>

### 後台管理

<p align="center">
  <img src="docs/screenshots/apps_modules.png" alt="Odoo 應用程式頁面 — WoOW Snippet Builder 模組出現在應用列表中，附安裝按鈕" width="720"/>
</p>
<p align="center"><em>應用程式 / 模組頁面 — WoOW Snippet Builder 準備安裝</em></p>

<p align="center">
  <img src="docs/screenshots/website_backend.png" alt="網站後台儀表板 — Odoo 18 網站管理面板" width="720"/>
</p>
<p align="center"><em>網站後台儀表板</em></p>

<p align="center">
  <img src="docs/screenshots/website_pages.png" alt="網站頁面列表 — 顯示可用頁面，包含 WoOW 展示頁面" width="720"/>
</p>
<p align="center"><em>網站頁面列表 — 含展示頁面</em></p>

<p align="center">
  <img src="docs/screenshots/snippet_filters_list.png" alt="後台 Filter 記錄列表 — 顯示預設的聯絡人與公司過濾器" width="720"/>
</p>
<p align="center"><em>片段過濾器記錄 — 預設的聯絡人與公司過濾器</em></p>

<p align="center">
  <img src="docs/screenshots/website_frontend.png" alt="網站前台檢視 — Odoo 網站前台呈現" width="720"/>
</p>
<p align="center"><em>網站前台總覽</em></p>

---

## 安裝說明

### 系統需求

- **Odoo 版本：** 18.0
- **必要依賴：** `website` 模組（Odoo 網站 App）
- **其他：** 無額外依賴。白名單中的其他模組（如 sale、hr）為選用——若未安裝，對應模型不會出現在下拉選單中。

### 安裝步驟

**1. 放置模組**

將 `woow_snippet_builder` 資料夾放入 Odoo 的 addons 路徑：

```bash
# 例如放在自訂 addons 路徑下
cp -r woow_snippet_builder /path/to/odoo/custom-addons/
```

**2. 更新模組列表**

```bash
# 方法一：命令列
./odoo-bin -d <your_database> --update=base --stop-after-init

# 方法二：在 Odoo 後台
# 設定 → 啟用開發者模式 → 應用程式 → 更新模組列表
```

**3. 安裝模組**

```bash
# 方法一：命令列
./odoo-bin -d <your_database> -i woow_snippet_builder

# 方法二：在 Odoo 後台
# 應用程式 → 搜尋「WoOW Snippet」→ 點擊「安裝」
```

<p align="center">
  <img src="docs/screenshots/apps_modules.png" alt="Odoo 應用程式頁面 — WoOW Snippet Builder 模組準備安裝" width="720"/>
</p>
<p align="center"><em>在 Odoo 應用程式頁面搜尋並安裝 WoOW Snippet Builder</em></p>

**4. 驗證安裝**

1. 進入前台網站
2. 點擊「編輯」進入網站編輯器
3. 在左側 BLOCKS 面板中確認有「WoOW Dynamic」群組
4. 群組中應有 4 個元件：Dynamic Content、Stat Card、Chart、Data Table

<p align="center">
  <img src="docs/screenshots/website_backend.png" alt="網站後台儀表板 — 安裝完成後的 Odoo 18 網站管理面板" width="720"/>
</p>
<p align="center"><em>網站後台儀表板 — 確認模組已安裝</em></p>

### 升級模組

```bash
./odoo-bin -d <your_database> -u woow_snippet_builder
```

> **注意：** 升級不會移除已放置在頁面上的元件，也不會改動你選過的設定。從 18.0.2.0.4 或更早版本升級時，舊統計卡片預設的目標值 100 會清空：用到進度條或門檻的卡片，請在自訂面板重新輸入目標值。舊儀表的最大值維持 100，適合百分比；其他數值請自行修改。存過的圖表、統計卡片或篩選條件，若用到現在不再顯示的技術欄位（例如金鑰、網址、序號），會顯示「目前無法顯示這項內容」，請改選其他欄位；資料表只會少掉該欄。所有設定儲存在 HTML 的 `data-*` 屬性中，升級僅更新程式碼和模板。

---

## 設定指南

### 操作流程

所有元件的設定都在網站編輯器中完成，不需要進入 Odoo 後台：

1. **進入編輯器** — 前往網站頁面，點擊右上角「編輯」
2. **拖放元件** — 從左側 BLOCKS 面板的「WoOW Dynamic」群組拖放元件到頁面
3. **設定資料** — 點選元件後，在右側 CUSTOMIZE 面板中設定資料來源和顯示方式
4. **儲存頁面** — 點擊右上角「儲存」

### 各元件設定說明

#### 統計卡片（Stat Card）

| 設定項目 | 必填 | 說明 |
|----------|------|------|
| Model（模型）| 是 | 選擇要查詢的資料模型 |
| Operation（運算）| 是 | count / sum / avg / min / max |
| Field（欄位）| sum/avg/min/max 時需要 | 要聚合的數字欄位 |
| Group By（分組）| 否 | 按欄位分組顯示明細，明細與卡片使用相同的運算 |
| Style（樣式）| 否 | default / progress / trend / threshold |
| Target Value | progress/threshold 時需要 | 目標值。預設空白，輸入前只顯示數字 |
| Previous Value | trend 時需要 | 前期比較值。預設空白 |
| Domain（條件）| 否 | Odoo Domain 過濾語法 |

<p align="center">
  <img src="docs/screenshots/showcase_hero.png" alt="四種統計卡片樣式 — 預設顯示原始計數、進度條 42%、趨勢正向增長、閾值警告色" width="720"/>
</p>
<p align="center"><em>統計卡片樣式 — 預設、進度條、趨勢、閾值，使用即時資料呈現</em></p>

#### 圖表（Chart）

| 設定項目 | 必填 | 說明 |
|----------|------|------|
| Model（模型）| 是 | 選擇要查詢的資料模型 |
| Chart Type（圖表類型）| 是 | 10 種圖表類型 |
| Label Field（標籤欄位）| 是 | X 軸分類欄位 |
| Value Field（數值欄位）| 是 | Y 軸數值欄位，或選「筆數」計算記錄筆數 |
| Series Field（系列欄位）| 否 | 多系列分組欄位 |
| Gauge Max | gauge 類型時需要 | 儀表板最大值。預設空白；舊版的儀表沒改過時是 100，適合百分比 |
| Domain（條件）| 否 | Odoo Domain 過濾語法 |

<p align="center">
  <img src="docs/screenshots/showcase_charts.png" alt="圖表元件設定為長條圖與圓餅圖 — 按 country_id 分組的聯絡人數量" width="720"/>
</p>
<p align="center"><em>圖表設定為長條圖 + 圓餅圖 — 按國家分組的聯絡人數量</em></p>

#### 資料表格（Data Table）

| 設定項目 | 必填 | 說明 |
|----------|------|------|
| Model（模型）| 是 | 選擇要查詢的資料模型 |
| Columns（欄位）| 是 | 從清單新增、移除，拖曳調整順序 |
| Page Size（每頁筆數）| 否 | 10 / 25 / 50 / 100 |
| Searchable（可搜尋）| 否 | 是否顯示搜尋框 |
| Sortable（可排序）| 否 | 是否啟用欄位排序 |
| Domain（條件）| 否 | 按「選擇篩選條件…」點選，或輸入 Odoo Domain（統計卡片與圖表也有）。網站頁面不能用的條件（「在此範圍內」、「不含」、「開首為」、關聯資料的欄位）會當場說明原因，不會存進去 |

Home Assistant 實體的表格預設顯示名稱、目前數值、單位、狀態、區域與最後變動時間。

<p align="center">
  <img src="docs/screenshots/showcase_data_table.png" alt="資料表格使用 res.partner 模型 — 顯示姓名、電子郵件、城市欄位，含搜尋與分頁功能" width="720"/>
</p>
<p align="center"><em>資料表格設定為 res.partner — 搜尋、排序、分頁瀏覽記錄</em></p>

#### 動態內容（Dynamic Content）

| 設定項目 | 必填 | 說明 |
|----------|------|------|
| Filter（過濾器）| 是 | 選擇資料來源 Filter |
| Template（版型）| 是 | 選擇 6 種版型之一 |

<p align="center">
  <img src="docs/screenshots/showcase_dynamic_content.png" alt="動態內容使用卡片版型 — 聯絡人記錄含頭像與欄位值" width="720"/>
</p>
<p align="center"><em>動態內容使用卡片版型 — 透過通用欄位映射渲染聯絡人</em></p>

> **提示：** Dynamic Content 使用 Odoo 原生的 Filter 機制。模組安裝後預設提供「Contacts」和「Companies」兩個 Filter。若需查詢其他模型，可在後台「技術 → 網站 → 片段過濾器」中新增。

#### 自動更新

統計卡片、圖表與資料表格可每 30 或 60 秒重新讀取資料（最短 30 秒；以前存成 5 或 10 秒的區塊以 30 秒執行）。在網站編輯器裡、瀏覽器分頁隱藏時、區塊不在畫面內或有人正在區塊裡打字時不會更新。

#### 沒有資料可顯示時

每個區塊都會保留標題，並說明為什麼是空的。訪客看到一般的句子；在網站編輯器裡還會看到處理方式。

| 情況 | 訪客看到的文字 |
|------|----------------|
| 未登入、登入過期 | 請登入以檢視此內容。 |
| 沒有存取權限 | 您沒有檢視這些資料的權限。 |
| 沒有 HA 連線 | 尚未連接任何 Home Assistant。 |
| 沒有實體群組 | 目前沒有分享給您的 Home Assistant 裝置，請向管理員申請權限。 |
| 沒有資料 | 目前沒有可顯示的資料。 |
| 斷線 | 資料載入失敗，請檢查網路連線後重新整理頁面。 |
| 設定不正確、伺服器錯誤 | 目前無法顯示這項內容。 |
| 載入中、程式沒有執行 | 資料載入中…若一直沒有出現，請重新整理頁面。 |

Home Assistant 沒有連線，或超過一小時沒有送來資料時，區塊下方會顯示「資料可能過期，最後更新於 …」，表格裡的連線狀態也會顯示「已連線（資料可能過期）」。odoo_ha_addon 18.0.7.14 起由該模組判斷新舊（預設 5 分鐘，可設定）；一小時是較舊版本的判斷方式。

動態內容在編輯器裡找不到記錄時會顯示範例，並標上「示意」；訪客看不到範例。

### 片段過濾器記錄（後台）

動態內容元件依賴 `website.snippet.filter` 記錄。模組預設提供兩組過濾器：

<p align="center">
  <img src="docs/screenshots/snippet_filters_list.png" alt="後台 website.snippet.filter 記錄列表 — 顯示聯絡人與公司過濾器及其模型和模板配置" width="720"/>
</p>
<p align="center"><em>後台片段過濾器記錄 — 預設的聯絡人與公司過濾器</em></p>

### Domain 過濾語法

所有支援 Domain 的元件都使用 Odoo 標準過濾語法：

```python
# 基本格式
[('欄位名稱', '運算子', '值')]

# 常用範例
[('state', '=', 'sale')]                    # 已確認的銷售訂單
[('city', 'ilike', 'Taipei')]               # 城市包含 Taipei
[('amount_total', '>', 10000)]              # 金額大於 10000
[('create_date', '>=', '2024-01-01')]       # 2024 年後建立
[('state', 'in', ['sale', 'done'])]         # 狀態為已確認或已完成
[]                                           # 不過濾（查全部）
```

---

## 安全機制

### 模型白名單

自 18.0.2.0.2 起，統計卡、圖表、資料表格的資料端點需要登入（`auth='user'`，與正式站一致）：未登入訪客會收到一般的「session 過期」JSON-RPC 錯誤，元件改顯示「請登入以檢視此內容。」提示而不顯示資料。自 18.0.2.0.1 起，這些端點**不再使用 `sudo()`**：所有查詢都以登入使用者自己的權限執行（ACL、記錄規則、欄位 `groups`）。此外只接受 `_DEFAULT_ALLOWED_MODELS` 中以網站展示為目的的模型（未安裝的模型自動忽略）：

| 類別 | 模型 |
|------|------|
| **產品** | `product.template`、`product.product`、`product.public.category` |
| **活動** | `event.event`、`event.type` |
| **網站內容** | `website.page`、`blog.post`、`slide.channel` |
| **Home Assistant** | `ha.instance`、`ha.area`、`ha.device`、`ha.entity`、`ha.entity.history`、`ha.entity.group`、`ha.label`（只有 HA 使用者群組讀得到） |

聯絡人、使用者、公司、人資、會計、銷售、採購、庫存、CRM、專案、客服、問卷、車隊、維護等模型已移除。

### 安全設計決策

| 安全層面 | 實作方式 |
|----------|----------|
| **登入** | `/woow_snippet/stat`、`/chart`、`/data_table` 為 `auth='user'` + `readonly=True`；未登入一律拒絕（session 過期錯誤），元件顯示登入提示 |
| **資料讀取** | 資料端點與動態內容都以目前使用者的環境查詢（不使用 `sudo()`），ACL 與記錄規則都生效（例如入口網站使用者只看得到已發佈產品） |
| **動態內容篩選器** | `security/ir.model.access.csv` 給 `website.group_website_designer` 管理 `website.snippet.filter` 的完整權限；不給公開讀取權限（core 以 `sudo()` 渲染篩選器）。只有系統管理員（`base.group_system`）能把篩選器綁到尚未被任何篩選器使用的伺服器動作（`action_server_id`），因為 core 會替匿名訪客以 `sudo()` 執行它 |
| **模型存取控制** | 白名單機制 — 僅 `_get_allowed_models()` 內的模型可透過資料端點查詢 |
| **欄位** | 欄位必須存在、不可帶 `groups` 限制；用於 domain、分組、聚合、排序時必須是 stored 欄位。技術性欄位不作為網站內容；複製這類欄位、或宣告依賴這類欄位的欄位也一樣，中間隔了幾個欄位也算。計算欄位若沒有完整宣告依賴，就無法辨識；計算欄位也不會沿用來源欄位的 `groups`。請完整宣告依賴，自訂計算欄位放上網站前請先確認內容。關聯欄位會顯示對方紀錄的名稱，所以那個名稱也不可以含有機密內容 |
| **Domain 解析** | 只用 `ast.literal_eval`；只接受 `(欄位, 運算子, 值)` 與 `&`、`|`、`!`；禁止點號路徑；運算子限 `= != > >= < <= in not in ilike like`；關聯欄位只能比對 id |
| **動態內容** | 訪客的 `search_domain` 只能用 filter 的 `field_names`；比照 core 加上網站、公司、`is_published` 限制；封存的 `ir.filters` 不再對外提供 |
| **上限** | 分組最多 50 組、每頁最多 100 筆；數值參數會驗證（忽略 `nan`／`inf`） |
| **儲存的頁面** | 區塊只儲存設定（`data-*` 屬性、class 與周圍的文字），元件顯示的內容不會存進頁面。編輯器停止元件時會清空內容，伺服器儲存檢視與 HTML 欄位時套用同一規則；升級到 18.0.2.0.4 時會把既有頁面整理成相同狀態，升級到 18.0.2.0.5 時會再整理一次，補上先前漏掉的出貨頁副本。升級到 18.0.2.0.5 時，編輯過的 `/ha-dashboard` 副本裡有七個無法顯示資料的元件，設定若與出貨時完全相同就會更正。同一次升級也讓副本中沒改過的四個實體元件改用裝置的區域（實體沒有自己的區域時），更新沒改過的實例清單欄位，並清空舊統計卡片預設、編輯器改不了的目標值 100；舊儀表的最大值 100 保留 |
| **端點分離** | 編輯器端點需 `website.group_website_restricted_editor`；資料端點 `auth='user'` + `readonly=True` |
| **XSS 防護** | 統計卡、資料表格、圖表寫入 DOM 的值全部轉義（`_escapeHtml()`／`textContent`） |
| **擴展機制** | 可覆寫 `_get_allowed_models()` 方法自訂白名單 |

### 擴充白名單

如需新增允許查詢的模型，有兩種方式：

**方法一：直接修改**（適合內部部署）

在 `controllers/main.py` 的 `_DEFAULT_ALLOWED_MODELS` 集合中加入模型名稱。

**方法二：繼承覆寫**（建議方式）

```python
from odoo.addons.woow_snippet_builder.controllers.main import WoowSnippetController

class MyController(WoowSnippetController):
    def _get_allowed_models(self):
        return super()._get_allowed_models() | {'my.custom.model'}
```

---

## API 參考

所有端點使用 Odoo 的 JSON-RPC 協定（`type='json'`）。請以 `POST` 方式發送，`Content-Type: application/json`，並包含標準的 `jsonrpc: "2.0"` 封裝。

### 編輯器端點（auth='user'）

#### 取得可用模型列表

```
POST /woow_snippet/available_models
```

**回傳格式：**

```json
[
  {"model": "res.partner", "name": "Contact"},
  {"model": "sale.order", "name": "Sales Order"}
]
```

回傳白名單內且已安裝的模型，按技術名稱排序。

<p align="center">
  <img src="docs/screenshots/api_models.png" alt="API 回應 — /woow_snippet/models 端點回傳 28 個白名單模型的 JSON 陣列，含技術名稱與顯示名稱" width="720"/>
</p>
<p align="center"><em>API 回應 — /woow_snippet/models 回傳所有 28 個白名單模型及其顯示名稱</em></p>

---

#### 取得模型欄位

```
POST /woow_snippet/model_fields
```

**參數：**

| 名稱 | 類型 | 必填 | 說明 |
|------|------|------|------|
| `model_name` | string | 是 | 模型技術名稱 |

**回傳格式：**

```json
[
  {"name": "name", "string": "Name", "type": "char"},
  {"name": "email", "string": "Email", "type": "char"},
  {"name": "amount_total", "string": "Total", "type": "monetary"}
]
```

排除 `one2many`、`binary`、`serialized`、`properties`、`properties_definition` 類型及底線開頭的欄位。

<p align="center">
  <img src="docs/screenshots/api_fields_partner.png" alt="API 回應 — /woow_snippet/fields 端點回傳 res.partner 的欄位 JSON 陣列，含名稱、標籤及類型" width="720"/>
</p>
<p align="center"><em>API 回應 — /woow_snippet/fields 回傳 res.partner 的欄位名稱、標籤及類型</em></p>

---

### 資料端點（auth='user'，需登入）

#### 統計資料

```
POST /woow_snippet/stat
```

**參數：**

| 名稱 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `model_name` | string | （必填） | 模型技術名稱 |
| `operation` | string | `"count"` | 運算方式：count / sum / avg / min / max / count_distinct |
| `field_name` | string | `""` | 聚合欄位（sum/avg/min/max 時必填） |
| `group_by` | string | `""` | 分組欄位 |
| `domain` | string | `"[]"` | 過濾條件 |
| `sub_type` | string | `"default"` | 樣式：default / progress / trend / threshold |
| `target_value` | float | `100` | 目標值 |
| `threshold_warning` | float | `50` | 警告閾值百分比 |
| `threshold_danger` | float | `25` | 危險閾值百分比 |
| `previous_value` | float | `0` | 趨勢比較前期值 |

**回傳格式：**

```json
{
  "value": 42,
  "model_label": "商品",
  "sub_type": "default",
  "breakdown": [
    {"label": "分類 A", "value": 10},
    {"label": "分類 B", "value": 32}
  ]
}
```

---

#### 圖表資料

```
POST /woow_snippet/chart
```

**參數：**

| 名稱 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `model_name` | string | （必填） | 模型技術名稱 |
| `chart_type` | string | `"bar"` | 圖表類型（10 種） |
| `label_field` | string | `""` | 標籤欄位（X 軸） |
| `value_field` | string | `""` | 數值欄位（Y 軸） |
| `domain` | string | `"[]"` | 過濾條件 |
| `gauge_max` | float | `100` | 儀表板最大值 |
| `series_field` | string | `""` | 多系列分組欄位 |

**回傳格式：**

```json
{
  "labels": ["草稿", "已確認", "完成"],
  "datasets": [{"label": "總計", "data": [1000, 2500, 8000]}],
  "chart_type": "bar",
  "gauge_max": 100
}
```

---

#### 資料表格

```
POST /woow_snippet/data_table
```

**參數：**

| 名稱 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `model_name` | string | （必填） | 模型技術名稱 |
| `field_names` | string | `""` | 逗號分隔的欄位名稱 |
| `domain` | string | `"[]"` | 過濾條件 |
| `offset` | int | `0` | 分頁偏移量 |
| `limit` | int | `25` | 每頁筆數（1~100） |
| `sort_field` | string | `""` | 排序欄位 |
| `sort_order` | string | `"asc"` | 排序方向：asc / desc |
| `search_term` | string | `""` | 搜尋關鍵字 |

**回傳格式：**

```json
{
  "columns": [
    {"name": "name", "string": "姓名", "type": "char"},
    {"name": "email", "string": "電子郵件", "type": "char"}
  ],
  "rows": [
    {"id": 1, "name": "Alice", "email": "alice@example.com"},
    {"id": 2, "name": "Bob", "email": "bob@example.com"}
  ],
  "total": 150,
  "offset": 0,
  "limit": 25,
  "hidden_columns": [],
  "empty": false
}
```

`hidden_columns` 列出略過的欄位。三個資料端點都會回傳 `empty`：`false`，或沒有資料可顯示的原因（`no_module`：沒有安裝模型所屬的應用程式、`no_instance`、`no_entity_group`、`no_data`）；以及 `stale`：`false`，或 Home Assistant 資料可能過期時的 `{"updated": "…"}`（不知道時間時 `updated` 為 `false`）。

---

## 授權條款

本模組採用 [LGPL-3](https://www.gnu.org/licenses/lgpl-3.0.html) 授權。

```
Copyright (C) WoOW Technology (https://woowtech.com)

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU Lesser General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
```

---

<div align="center">

**[WoOW Technology](https://woowtech.com)** | [English README](README.md)

</div>
