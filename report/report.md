# 多代理人影音生成工作流程報告

## 專案目標

本專案以 `Hermes Agent` 為核心，設計一套可追蹤、可分工、可重現的多代理人 workflow，用來產生 `國立臺南大學資訊工程學系 60 秒形象宣傳影片` 的腳本規劃。整體目標不是直接生成影片檔，而是先建立一套清楚的代理人協作流程，將主題需求、場景規劃、文字腳本、視覺設計、優化建議與最終整合結果分階段完成，並保留完整的 handoff 與 execution trace，作為作業成果與後續影片製作依據。

## 執行環境

本專案的執行環境如下：

- 作業系統：Windows
- 執行平台：Hermes CLI
- 呼叫方式：`hermes chat -Q -q "<prompt>"`
- 串接腳本：`hermes_orchestrator.py`
- 輔助 baseline 腳本：`baseline/single_agent_baseline.py`
- 輸出格式：JSON handoff、Markdown trace、baseline JSON

也就是說，本 workflow 並不是概念性設計，而是由 Python 腳本在本機環境中實際呼叫 Hermes CLI，完成多代理人的 prompt 執行、資料傳遞與結果整合。


## 系統架構概念

本 workflow 採用線性多代理人流程，由 Python 腳本 `hermes_orchestrator.py` 負責調度。每個 agent 都有獨立的 prompt 與固定輸出 schema。各階段輸出會被存成 JSON handoff 檔，供後續相關 agent 讀取與使用。整體流程如下：

`Planner Agent -> Script Agent -> Visual Agent -> Reviewer Agent -> Finalizer Agent`

其中：

- `Planner Agent` 負責建立影片的整體場景骨架。
- `Script Agent` 讀取 planner 輸出後，在既有場景骨架上撰寫旁白與字幕。
- `Visual Agent` 讀取 planner 與 script 輸出後，在相同場景骨架上補上 visual direction。
- `Reviewer Agent` 會綜合讀取 planner、script、visual 三者輸出，不做審查判定，而是提出 5 個優化問題與改善方向。
- `Finalizer Agent` 讀取前面各階段輸出，根據 reviewer 的建議輸出最終整合腳本。

這種拆分方式可以避免單一 prompt 同時處理太多任務，也讓每一階段的責任邊界更清楚。

## Agent 設計

### 1. Planner Agent

Planner Agent 的任務是把使用者輸入的主題、受眾、核心訊息與影片長度，轉換成高層次的場景規劃。它不直接撰寫旁白與分鏡細節，而是輸出：

- `project_title`
- `target_audience`
- `core_message`
- `video_length_seconds`
- `tone`
- `scene_outline`
- `agent_task_list`

其中 `scene_outline` 是整套 workflow 的骨架，每個 scene 包含：

- `scene_id`
- `time_range`
- `purpose`
- `key_message`

Planner Agent 的 prompt 也明確限制：

- 總長度維持 60 秒
- 場景應保持高層次規劃
- 場景節奏大約以 3 到 5 秒為單位
- 不負責寫完整旁白、字幕或詳細 shot list

因此 planner 的定位比較像導演前期規劃者，而不是直接寫完所有內容的 agent。

對應 schema 概念如下：

```json
{
  "project_title": "string",
  "target_audience": ["string"],
  "core_message": "string",
  "video_length_seconds": 60,
  "tone": "string",
  "scene_outline": [
    {
      "scene_id": 1,
      "time_range": "string",
      "purpose": "string",
      "key_message": "string"
    }
  ]
}
```

### 2. Script Agent

Script Agent 的任務是承接 planner 的 `scene_outline`，將每個 scene 轉換為文字內容。它輸出的重點是：

- `narration`
- `subtitle`
- `estimated_seconds`

Script Agent 的 prompt 特別要求：

- 必須沿用 planner 定義的 scene 數量、順序與時間範圍
- 不可自行新增、合併、刪除或重排場景
- 文字必須自然、精簡、適合對應秒數

也就是說，Script Agent 只負責「把 planner 的場景骨架寫成可講出口的腳本」，而不負責更動結構。

對應 schema 概念如下：

```json
{
  "project_title": "string",
  "voice_tone": "string",
  "estimated_total_seconds": 60,
  "scenes": [
    {
      "scene_id": 1,
      "time_range": "string",
      "scene_goal": "string",
      "narration": "string",
      "subtitle": "string",
      "estimated_seconds": "number"
    }
  ]
}
```

### 3. Visual Agent

Visual Agent 會讀取 planner 與 script 的結果，在相同場景架構下補上視覺設計。它的輸出包含：

- `storyboard`
- `shots`
- `asset_list`
- `capture_notes`

Visual Agent 的定位不是自由發揮另一支新影片，而是把既有腳本具象化，回答「這段要拍什麼、怎麼呈現、需要哪些素材」。

此外，prompt 中也要求：

- 必須維持與 planner 相同的 scene 數量、順序與時間範圍
- 視覺內容要能支持 scene goal 與 narration
- 若有拍攝風險、安全或授權問題，要寫在 `capture_notes`

因此 visual 的角色比較接近視覺設計師與分鏡輔助規劃者。

對應 schema 概念如下：

```json
{
  "style_direction": "string",
  "scenes": [
    {
      "scene_id": 1,
      "time_range": "string",
      "storyboard": "string",
      "shots": ["string"],
      "asset_list": ["string"],
      "capture_notes": "string"
    }
  ]
}
```

### 4. Reviewer Agent

Reviewer Agent 的任務是擔任優化者。它會同時讀取 planner、script 與 visual 的結果，找出當前 workflow 的可改善之處。

它的輸出結構包含：

- `optimization_questions`
- `priority_revisions`
- `overall_feedback`

其中 `optimization_questions` 固定要求 5 題，每題都要包含：

- `question`
- `observation`
- `suggestion`

這種設計的目的是讓 reviewer 不只是指出問題，而是用「問題 -> 觀察 -> 建議」的方式給 finalizer 可以直接採納的修改方向。prompt 也要求至少有一題要檢查 wording 是否誇大、是否超出可支持的證據範圍。

換句話說，reviewer 的定位是優化型代理人，而不是裁判型代理人。

對應 schema 概念如下：

```json
{
  "optimization_questions": [
    {
      "question": "string",
      "observation": "string",
      "suggestion": "string"
    }
  ],
  "priority_revisions": ["string"],
  "overall_feedback": "string"
}
```

### 5. Finalizer Agent

Finalizer Agent 的任務是整合所有前面 agent 的成果，並優先吸收 reviewer 的優化建議。它的輸出包含：

- `project_title`
- `final_summary`
- `applied_improvements`
- `final_script`

其中 `final_script` 是最終整合腳本，每個 scene 必須同時包含：

- `narration`
- `subtitle`
- `visual`

Finalizer Agent 的 prompt 特別限制：

- 必須沿用 planner 的 scene 數量、順序與時間範圍
- 不可 merge、split、remove、reorder scenes
- 必須在 `applied_improvements` 中說明採用了哪些 reviewer 建議

因此 finalizer 的職責不是重新規劃影片，而是在既有架構中完成修稿與整合。

對應 schema 概念如下：

```json
{
  "project_title": "string",
  "final_summary": "string",
  "applied_improvements": ["string"],
  "final_script": [
    {
      "scene_id": 1,
      "time_range": "string",
      "narration": "string",
      "subtitle": "string",
      "visual": "string"
    }
  ]
}
```

## Prompt 設計方法

本專案的 prompt 設計採用「角色 + 職責 + 輸出要求」三段式結構。每個 agent prompt 都包含：

1. `You are the ... Agent`
2. `Responsibilities`
3. `Output Requirements`

這種寫法的好處是：

- 先建立 agent 身分與任務邊界
- 再限制它要做什麼、不該做什麼
- 最後配合 schema 指定輸出格式

除了 `agents/*.md` 中的人類可讀 prompt 之外，程式也會在執行時自動把以下資訊加進完整 prompt：

- agent description
- required output schema
- user brief
- available handoff

因此 Hermes 實際收到的是一份完整的結構化指令，而不只是單一段自然語言。

## Agent 之間的溝通方式

本 workflow 的 agent 溝通不是直接多輪對話，而是透過 `handoff/*.json` 進行資料交換。流程如下：

1. `Planner Agent` 產出 `01_planner_output.json`
2. `Script Agent` 讀取 planner 輸出後，產出 `02_script_output.json`
3. `Visual Agent` 讀取 planner 與 script 輸出後，產出 `03_visual_output.json`
4. `Reviewer Agent` 讀取 planner、script、visual 三者後，產出 `04_reviewer_feedback.json`
5. `Finalizer Agent` 讀取所有先前輸出後，產出 `05_final_plan.json`

這種方法的優點有三個：

- 每個階段的中間結果都能保存，方便檢查與 debug
- 每個 agent 的責任邊界清楚，不會互相覆蓋
- execution trace 可完整記錄 prompt 與 output，符合多代理人作業要求

## Python 串接流程

`hermes_orchestrator.py` 是整套 workflow 的執行核心。它主要負責以下工作：

### 1. 定義 agent 規格

程式中的 `AGENT_SPECS` 會定義每個 agent：

- `key`
- `prompt_file`
- `output_file`
- `schema`
- `description`

也就是說，這裡決定了每個 agent 要讀哪個 prompt、輸出到哪個檔案，以及預期的 JSON 結構。

### 2. 建立 user brief

程式會從 CLI 參數建立 `user_brief`，內容包含：

- `project_title`
- `topic`
- `target_audience`
- `core_message`
- `tone`
- `video_length_seconds`
- `platform`
- `constraints`

這份 brief 會被提供給每一個 agent，作為整個 workflow 的共同任務背景。

### 3. 組合完整 prompt

`compose_agent_input()` 會把以下內容整合成一份完整 prompt：

- `agents/*.md` 的文字 prompt
- `required_output_schema`
- `user_brief`
- `available_handoff`

因此每個 agent 都能同時看到：

- 自己的角色說明
- 該輸出的格式
- 使用者需求
- 上一階段的成果

### 4. 呼叫 Hermes CLI

目前的 Hermes 呼叫方式是：

```bash
hermes chat -Q -q "<prompt>"
```

Python 會透過 `subprocess.run()` 執行這個命令，取得 Hermes 回傳結果，再用 `try_extract_json()` 解析成 JSON。

### 5. 保存 handoff 與 trace

每個 agent 執行完成後：

- 解析好的 JSON 會存進 `handoff/`
- prompt 與 output 會被寫進 `traces/execution_trace_*.md`

這讓整套 workflow 不只是能跑，而是能被回顧、展示與評估。

其中 trace 的保存方式是：程式在執行 `orchestrate()` 時，會先建立一個 `trace_lines` 清單，依序記錄 user brief、每個 agent 的 prompt，以及每個 agent 的 output。等所有 agent 都完成後，再由 `save_trace()` 將這些內容合併寫入 `traces/` 目錄下的 Markdown 檔案。檔名格式為 `execution_trace_YYYYMMDD_HHMMSS.md`，例如本次執行所產生的 `traces/execution_trace_20260628_190122.md`。因此 trace 並不是手動整理的紀錄，而是由系統在執行流程中自動生成的 execution log。

## 實際執行紀錄

本專案實際使用以下命令執行 workflow：

```bash
python hermes_orchestrator.py --title "國立臺南大學資訊工程學系 60 秒形象宣傳影片" --topic "國立臺南大學資訊工程學系（NUTN CSIE）形象宣傳" --audience 高中生 新生 家長 一般觀眾 --message "內容聚焦於資工系學習特色、資訊科技能力培養、理論與實務並重、專題實作、團隊合作、學生發展與新生招生形象，可涵蓋程式設計、人工智慧、資料、系統、網路、影像處理、物聯網等資訊工程領域。內容需簡潔、真實、不誇大，不得虛構師資、設備、排名、錄取分數、招生名額、就業率、競賽成果、研究成果或其他未經證實資訊；若引用官方資訊，應以國立臺南大學資訊工程學系官方公告為準。" --tone "clear, positive, practical, truthful, grounded"
```

執行結果顯示 workflow 已成功完成，終端回傳結果為：

```text
Done.
Final plan: handoff/05_final_plan.json
Trace: traces/execution_trace_20260628_190122.md
```

這次執行會產生以下重要成果：

- `handoff/01_planner_output.json`
- `handoff/02_script_output.json`
- `handoff/03_visual_output.json`
- `handoff/04_reviewer_feedback.json`
- `handoff/05_final_plan.json`
- `traces/execution_trace_*.md`

其中 `handoff/05_final_plan.json` 為最終整合腳本，`traces/execution_trace_20260628_190122.md` 則保留了本次執行時各 agent 的 prompt 與輸出內容，可作為 execution trace 與 workflow 驗證依據。

## 腳本生成流程

本專案的腳本不是一次生成，而是逐步收斂：

### 階段一：主題轉場景

Planner Agent 先把「台南大學資工系的 60 秒形象宣傳」轉成 60 秒內的場景骨架，決定每一段的時間與重點訊息。

### 階段二：場景轉文字

Script Agent 依據 planner 的 scene outline，為每一段補上旁白與字幕，使內容能真正被說出口與被觀眾閱讀。

### 階段三：文字轉視覺

Visual Agent 再根據同樣的 scene 結構，把每段文字轉成對應的畫面規劃與視覺說明。

### 階段四：優化檢查

Reviewer Agent 不重新寫腳本，而是檢查：

- 語氣是否誇大
- 節奏是否過碎
- 畫面是否有敘事主線
- 內容是否 grounded
- 視覺是否可執行

然後產出 5 個具體的優化問題與修正方向。

### 階段五：整合修稿

Finalizer Agent 依 reviewer 的建議，將 narration、subtitle、visual 三者整合成最終版本，同時維持 planner 原本的 scene 結構不變。

## 本次 workflow 的特點

本專案的 workflow 有幾個重要設計重點：

- 用 planner 控制整體 scene skeleton，避免後續 agent 各自發散
- 用 script 與 visual 分工處理文字與畫面，降低單一 agent 負擔
- 用 reviewer 提供具體優化建議，作為 finalizer 修稿依據
- 用 finalizer 統一修稿，讓最後輸出變成單一可用腳本
- 用 JSON handoff 與 trace 紀錄整個協作過程

這些設計讓 workflow 更符合多代理人作業要求，也更容易展示「agent 真的有分工、有 handoff、有 trace」。

## Baseline 比較

為了比較 multi-agent workflow 與單一代理人的差異，本專案另外實作了 `baseline/single_agent_baseline.py`，並以與 multi-agent 相同的 user brief 執行一次單一代理人生成。其輸出結果存放於 `baseline/single_agent_output.json`。

本次 baseline 使用的執行指令如下：

```bash
python baseline/single_agent_baseline.py --title "國立臺南大學資訊工程學系 60 秒形象宣傳影片" --topic "國立臺南大學資訊工程學系（NUTN CSIE）形象宣傳" --audience 高中生 新生 家長 一般觀眾 --message "內容聚焦於資工系學習特色、資訊科技能力培養、理論與實務並重、專題實作、團隊合作、學生發展與新生招生形象，可涵蓋程式設計、人工智慧、資料、系統、網路、影像處理、物聯網等資訊工程領域。內容需簡潔、真實、不誇大，不得虛構師資、設備、排名、錄取分數、招生名額、就業率、競賽成果、研究成果或其他未經證實資訊；若引用官方資訊，應以國立臺南大學資訊工程學系官方公告為準。" --tone "clear, positive, practical, truthful, grounded"
```

single-agent baseline 的特點是：

- 只用一次 prompt 就產生完整 scenes 結果
- 輸出速度較快，流程較短
- 結果通常較濃縮，場景數量較少

然而，從本次 baseline 輸出可觀察到幾個限制。首先，single-agent 結果雖然可以快速生成完整 scene 規劃，但較容易出現偏通用的宣傳語句，例如「探索科技的無限可能」或「一起定義未來」等，這些 wording 與本專案要求的 grounded、truthful、non-exaggerated 目標相比，仍顯得較抽象。其次，single-agent 沒有中間 handoff，因此無法清楚區分「場景規劃」、「腳本文字」與「視覺設計」是如何形成的，也較難對單一部分進行修正。再次，single-agent 結果缺乏 reviewer 角色，因此當內容出現過度宣傳、素材假設過多或節奏不理想時，不容易在流程中被系統性指出與修正。

相較之下，本專案的 multi-agent workflow 具有幾個明顯優勢：

- planner 先建立 scene skeleton，使後續 agent 能在同一結構上協作
- script 與 visual 分別處理文字與畫面，責任邊界更清楚
- reviewer 會提出 5 個優化問題，使修稿依據更明確
- finalizer 能根據 reviewer 的建議整合出較穩定的最終腳本
- 整個流程保留 handoff 與 trace，較適合作為作業評分證據

因此，single-agent baseline 適合作為快速產生初稿的方式，但若以本次課程要求來看，multi-agent workflow 在可追蹤性、可優化性、可說明性與結果控制方面都更具優勢。

## 結論

本專案建立了一套以 Hermes Agent 為核心的多代理人影音生成 workflow，將影片企劃拆解成規劃、撰稿、視覺設計、優化與整合五個階段。透過固定 prompt、結構化 schema、JSON handoff 與 execution trace，本系統能清楚展示 agent 分工方式、prompt 設計邏輯與最終腳本收斂流程。相較於 single-agent 一次生成的方式，這套方法更具可追蹤性、可修改性與可說明性，也更適合作為本次課程的多代理人影音生成專題成果。
