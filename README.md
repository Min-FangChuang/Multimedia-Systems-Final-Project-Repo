# 多媒體系統期末專案

## 專案概述

- 專案名稱：`國立臺南大學資訊工程學系 60 秒形象宣傳影片`
- 使用平台：`Hermes Agent` 
- 專案目標：建立一個可追蹤、可分工、可重現的多代理人 workflow，產出 60 秒短影片企劃、結構化 handoff 檔案與 execution trace。

## Repo 結構與內容

### `agents/`

- 存放各 agent 的 prompt 檔案。
- 包含：
  - `planner_agent.md`
  - `script_agent.md`
  - `visual_agent.md`
  - `reviewer_agent.md`
  - `finalizer_agent.md`
- 內容用途：定義每個 agent 的角色、責任與輸出要求。

### `handoff/`

- 存放各 agent 執行後的 JSON 輸出。
- 這些檔案也是 agent 之間的資料交換格式。
- 包含：
  - `01_planner_output.json`
  - `02_script_output.json`
  - `03_visual_output.json`
  - `04_reviewer_feedback.json`
  - `05_final_plan.json`

### `traces/`

- 存放每次 workflow 執行時自動生成的 execution trace。
- trace 內容包含 user brief、各 agent 的 prompt 與各 agent 的 output。

### `baseline/`

- 存放 single-agent baseline 的腳本、比較說明與 baseline 輸出。
- 包含：
  - `single_agent_baseline.py`
  - `single_agent_output.json`

### `report/`

- 存放報告相關檔案。
- `report.md`、`report.html`、`report.pdf` 為相同報告內容的不同格式版本。
- `report.md` 為原始 Markdown 檔。
- `report.html` 與 `report.pdf` 為由 `report.md` 轉出的檔案。
- 轉檔方式：先使用 `pandoc report.md -s -o report.html` 產生 HTML，再由瀏覽器列印為 PDF。

### `outputs/`

- 存放最終成果與素材來源說明。
- 內容包含：
  - `asset_sources.md`
  - `final_video.mp4`
  - `subtitles.srt`

### `hermes_orchestrator.py`

- 多代理人 workflow 的主程式。
- 功能包含：
  - 建立 user brief
  - 載入 agent prompt
  - 呼叫 Hermes CLI
  - 解析 JSON 輸出
  - 寫入 handoff 檔與 trace 檔

## Workflow 摘要

- `Planner Agent`：產生專案 brief 與 scene outline
- `Script Agent`：依照 planner 的 scene 架構撰寫旁白與字幕
- `Visual Agent`：依照相同 scene 架構補上 storyboard、visual direction 與素材需求
- `Reviewer Agent`：提出 5 個優化問題與改善建議
- `Finalizer Agent`：根據 reviewer 的建議整合成最終腳本

## Hermes 執行方式

可使用以下指令執行 workflow：

```bash
python hermes_orchestrator.py --title "國立臺南大學資訊工程學系 60 秒形象宣傳影片" --topic "國立臺南大學資訊工程學系（NUTN CSIE）形象宣傳" --audience 高中生 新生 一般觀眾 --message "展示國立臺南大學資訊工程學系結合理論與實作的學習特色，以及培養專業人才的系上價值" --tone "clear, positive, practical"
```

補充說明：

- 若 `agents/*.md` 尚不存在，腳本會自動建立預設 prompt 檔。
- Hermes 呼叫方式為 `hermes chat -Q -q "<prompt>"`。
- 最終整合結果會輸出到 `handoff/05_final_plan.json`。

## 必要成果位置

- 最終影片：`outputs/final_video.mp4`
- 字幕檔（可選但建議）：`outputs/subtitles.srt`
- 素材來源清單：`outputs/asset_sources.md`
- Baseline 腳本：`baseline/single_agent_baseline.py`
- Baseline 輸出：`baseline/single_agent_output.json`
- Baseline 比較說明：`report.md`
- Execution trace：`traces/`

## 零付費 token 聲明

- 本專案以零付費 token 可完成為原則設計 workflow。
- repo 主要呈現 prompt、JSON handoff、execution trace 與最終整合腳本。
- 最終影片可搭配自製素材、開放授權素材與免費剪輯工具完成。

## 素材與安全說明

- 優先使用自製或開放授權素材。
- 若影片中出現可辨識人物，需先取得肖像權同意。
- 避免未查證資訊、螢幕上的私人資料，以及未經確認可使用的第三方 Logo。

## 加分主題標示

- 本專案主題為 `NUTN CSIE 60-second promotional video`。
