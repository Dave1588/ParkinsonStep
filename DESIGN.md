# ParkinsonStep 設計文件（DESIGN.md）

巴金森氏症步態凍結（Freezing of Gait, FoG）即時偵測與提示代理人。

本文件依課程規定的順序說明：Problem → Requirements → Architecture → Components → Data → AI/Analytics → Domain Knowledge → Algorithm → Implementation Mapping → How to Run → Results → Limitations。目標是**原開發者不在時，下一位開發者讀 README.md＋本文件就能理解、執行、驗證並繼續開發**。安裝與操作步驟在 [README.md](README.md)；重要設計決定另有 ADR（`docs/adr/`）。

---

## 1. Problem

巴金森氏症患者走路時可能突然「腳黏在地上」，雖然想往前走，腳卻踏不出去，這就是步態凍結（FoG）。凍結時上身仍往前，容易向前撲倒受傷。

外部節律提示（cueing：節拍器、語音口令、震動）能幫患者恢復步伐，但**一直開著的節拍器**會讓患者習慣而失效，也令人厭煩。比較好的做法是**按需提示（on-demand cueing）**：只在凍結發生的那一刻提示。

所以需要兩件事：

1. **患者端**：鞋墊即時偵測凍結並立刻提示，患者不需要做任何操作。
2. **照護者／物理治療師端**：能用自然語言問「這週凍結幾次？多在什麼情境？」，並拿到有數據、有出處的週報。

與「老人跌倒通知」類題目的區別：本系統在**凍結當下偵測並介入**，不是跌倒之後才通知。

## 2. Requirements

**功能需求**

| # | 需求 | 驗證方式 |
|---|---|---|
| F1 | 從腳踝 IMU（模擬鞋墊位置）即時偵測凍結 | LOSO 實驗（§11）、`tests/test_live_detector.py` |
| F2 | 偵測到凍結的瞬間發出提示（震動或語音），同一段警報只提示一次 | `tests/test_demo_stream.py` |
| F3 | 每個判斷與提示存進事件資料庫，可以回頭查 | `tests/test_event_store.py` |
| F4 | 照護者用自然語言提問，Agent 自己選工具、取得數字與知識，回答附出處 | `tests/test_caregiver_agent.py` |
| F5 | 醫療相關回答附免責聲明（不取代醫師判斷） | `tests/test_caregiver_agent.py` |
| F6 | 產生每週週報（Markdown＋PDF＋圖） | `tests/test_weekly_report.py` |
| F7 | Dashboard 呈現即時波形、偵測狀態、提示、歷史、對話、週報與實驗結果 | `tests/test_dashboard_app.py` |

**非功能需求**

| # | 需求 | 做法 |
|---|---|---|
| N1 | 偵測 → 提示 < 1 秒 | LLM 不在即時迴路，只用 ML＋規則；每個視窗都量端到端延遲 |
| N2 | 無硬體、無 API key 也能跑完 Demo 與全部實驗 | 虛擬鞋墊重播資料集；Agent 預設離線模式 |
| N3 | 可重現 | 一行指令跑完全部實驗，固定 seed，重跑數字相同；套件版本鎖定 |
| N4 | 誠實 | 論文與簡報的數字都來自 `results/`；模擬資料一律標明 |
| N5 | 可替換 LLM 供應商 | LLM 包在 adapter 介面後面（§4.4） |

## 3. Architecture

### 3.1 系統架構（對應作業規範 ①–⑧）

```mermaid
flowchart LR
    subgraph P["① 患者"]
        INS["虛擬鞋墊<br/>Daphnet 64 Hz 重播"]
        CUE["震動／語音提示"]
    end
    subgraph C["① 照護者／物理治療師"]
        ASK["自然語言提問"]
    end
    INS -- "② IMU 串流<br/>MQTT" --> DA["④ Data Acquisition<br/>MQTT 訂閱・SQLite 事件庫"]
    ASK -- "② 問題<br/>Streamlit chat" --> AG["③ Planner & Reasoning Agent<br/>意圖 → 選工具 → 多步呼叫<br/>（離線規則／Gemini）"]
    DA --> AE["⑤ Analytics Engine<br/>視窗特徵 → Random Forest → 平滑<br/>事件統計・時段分布・Isolation Forest"]
    AG --> AE
    AG --> DK["⑥ Domain Knowledge<br/>14 張知識卡・TF-IDF 檢索"]
    AE --> DE["⑦ Decision / Recommendation<br/>即時：觸發 cue<br/>照護者：統計＋知識 → 建議・出處・免責"]
    DK --> DE
    DE --> CUE
    DE --> OUT["⑧ Output & Interaction<br/>Streamlit Dashboard・週報 PDF"]
    OUT --> C
```

| # | 模組 | 本系統的實作 |
|---|---|---|
| ① | User / Scenario | 患者（被動接收即時提示）、照護者／物理治療師（對話、週報） |
| ② | Query / Input | 虛擬鞋墊 IMU 串流（MQTT）；照護者自然語言提問（Streamlit chat、CLI） |
| ③ | Planner & Reasoning Agent | 照護者 Agent：意圖判斷 → 選工具 → 多步呼叫；離線關鍵字規則或 Gemini function calling |
| ④ | Data Acquisition | MQTT 訂閱（amqtt broker＋paho-mqtt）、SQLite 事件資料庫查詢 |
| ⑤ | Analytics Engine | 2 秒視窗特徵＋Random Forest＋因果平滑；事件統計、時段／情境分布、Isolation Forest 異常日 |
| ⑥ | Domain Knowledge | 14 張繁中 Markdown 知識卡（DOI 已查證）＋TF-IDF 檢索 |
| ⑦ | Decision / Recommendation | 即時：警報開始時觸發一次 cue；照護者：依統計＋知識卡給建議，附出處與免責 |
| ⑧ | Output & Interaction | Streamlit Dashboard（5 頁）、週報 Markdown／PDF、console 提示 |

課程能力對應：TALK（照護者對話）、KNOW（知識卡）、SENSE（IMU／MQTT）、ANALYZE（ML、統計、異常偵測）、THINK（工具選擇與多步呼叫）、SHOW（Dashboard、週報、即時提示）。以模擬串流實現 Level 3（IoT Autonomous Agent）。

### 3.2 兩條迴路

系統刻意拆成兩條互不依賴的迴路：

| | 即時迴路（患者） | 照護者迴路 |
|---|---|---|
| 時間要求 | < 1 秒 | 數秒可接受 |
| 決策者 | Random Forest＋平滑＋門檻（確定性） | Agent（離線規則或 Gemini）選工具，工具算數字 |
| LLM | **不使用** | 只負責理解問題、選工具、措辭 |
| 失敗時 | MQTT 失敗退回 in-process queue | Gemini 失敗退回離線模式 |

這呼應課程原則「LLM 負責理解與解釋；Analytics Engine 負責計算與證據」：數字一律由工具算，出處與免責聲明由程式附上，不依賴模型輸出。

### 3.3 處理流程（Flowchart）

```mermaid
flowchart TD
    S([虛擬鞋墊送出 8 個樣本的封包]) --> T{MQTT 可用?}
    T -- 是 --> M[MQTT broker] --> R[偵測端收到封包]
    T -- 否 --> Q[in-process queue] --> R
    R --> G{換片段或<br/>時間不連續?}
    G -- 是 --> RS[清空視窗與平滑] --> B
    G -- 否 --> B[樣本加入 2 秒緩衝]
    B --> W{滿一個視窗<br/>且到步長?}
    W -- 否 --> S
    W -- 是 --> F[算 28 個特徵] --> RF[Random Forest 機率] --> SM[最近 4 視窗平均]
    SM --> A{平均 ≥ 0.5?}
    A -- 否 --> N[警報關閉] --> DB
    A -- 是 --> O{上一視窗<br/>已在警報?}
    O -- 否 --> CUE[發出 cue：震動／語音] --> DB
    O -- 是 --> DB[(寫入 events.db)]
    DB --> S

    U([照護者提問]) --> K{有 GEMINI_API_KEY?}
    K -- 否 --> OR[離線：關鍵字規則選工具]
    K -- 是 --> GM[Gemini function calling<br/>最多 5 輪]
    GM -- 呼叫失敗 --> OR
    GM -- 工具參數錯 --> GM
    OR --> TL[工具：事件查詢・統計・分布・知識檢索・週報]
    TL --> AN{離線模式：有異常日<br/>且還沒查知識?}
    AN -- 是 --> KB[檢索「何時回診」知識卡] --> ANS
    AN -- 否 --> ANS[組成回答＋出處]
    GM --> GT[模型選的工具] --> ANS
    ANS --> MD{醫療問題?}
    MD -- 是 --> DIS[附免責聲明] --> OUT([回答／週報])
    MD -- 否 --> OUT
```

## 4. Components

### 4.1 資料與特徵（`src/daphnet.py`、`src/features.py`、`src/build_features.py`）

- `fetch_dataset` 從 UCI 下載 Daphnet zip，驗證 SHA-256 後解壓到 `data/raw/`。
- `load_recording` 讀一個錄製檔，只留腳踝三軸與凍結標註，丟棄標註 0（非實驗時段），並把被丟棄區段切開的部分標成不同的 `segment`。
- `extract_windows` 在每個連續片段內滑動視窗（不跨受試者、run、segment），每個視窗算特徵與標籤。`window_features` 是同一套計算的單一視窗版，給即時串流用，兩者由測試保證一致。

### 4.2 偵測器（`src/detection.py`）

- `make_detector(name)`：`freeze_index`（門檻法）、`logistic_regression`、`random_forest`，全部是 `fit(X, y)`／`predict_proba(X)` 介面。
- `smooth`（批次）與 `StreamingSmoother`（逐窗）：因果移動平均，兩者輸出相同。
- `alarms_from_probabilities`：機率 → 平滑 → 門檻 → 每個視窗的 0/1 警報，每個連續片段重新開始。

### 4.3 即時串流（`src/stream/`）

| 檔案 | 角色 |
|---|---|
| `insole.py` | 虛擬鞋墊：以 `64 Hz × 倍速` 重播，每 8 個樣本（1 倍速下 125 ms）一包，每個樣本蓋上「被量測」的時間 `sensed_at` |
| `bus.py` | 傳輸：啟動內嵌 amqtt broker、用 paho-mqtt 收發（topic `parkinsonstep/insole/imu`，QoS 0）；broker 或連線失敗時退回同介面的 in-process queue |
| `messages.py` | `Sample`、`Decision` 與封包編解碼（空封包＝串流結束） |
| `live.py` | `LiveDetector`：逐樣本累積視窗 → 特徵 → 模型 → 平滑 → 門檻；警報開始的那一個視窗 `cue = True` |
| `cues.py` | 模擬提示（console 輸出震動或語音文字） |
| `store.py` | `EventStore`：SQLite `sessions`／`windows`／`cues` 三張表 |
| `demo.py` | `run_demo` 串起整條管線，CLI 入口 |

**端到端延遲**＝視窗最後一個樣本被量測的時間 → 偵測判斷完成（有 cue 的視窗則算到 cue 發出），包含封包累積、MQTT 傳輸、特徵與推論。超過 20 倍速時視窗會排隊等推論，量到的延遲反映的是倍速，不是系統本身（程式會提示）。

傳輸中掉封包（MQTT QoS 0）時，偵測端看到時間不連續，會像換片段一樣重新開始視窗與平滑，不會把缺口兩側拼成同一個視窗。

### 4.4 照護者 Agent（`src/agent/`）

| 檔案 | 角色 |
|---|---|
| `agent.py` | `CaregiverAgent.ask`：交給 LLM adapter 選工具與措辭；**出處與醫療免責由程式附上** |
| `llm.py` | Adapter 介面 `run(question, toolbox) -> (text, calls)`。`OfflineLLM`：關鍵字規則選工具（一個問題可觸發多個工具）；`GeminiLLM`：`google-genai` function calling，手動迴圈最多 5 輪，每次呼叫都記錄。`make_llm` 依 `GEMINI_API_KEY` 選擇 |
| `tools.py` | `Toolbox`：五個工具（下表），每個回傳 `summary`（離線模式直接顯示）、`data`（給 Gemini 讀的數字）、`sources`（出處） |
| `report.py` | 週報 Markdown、圖（matplotlib）與 PDF（嵌入微軟正黑體） |
| `fog_log.py`、`simulate.py` | 模擬 4 週照護紀錄（§5.4） |
| `__main__.py` | CLI：單一問題、`--demo`、`--report`；讀 `.env` |

| 工具 | 內容 |
|---|---|
| `query_events` | 事件明細（時間、情境、持續秒數、是否有提示），可依情境、筆數篩選 |
| `event_stats` | 次數、與前一期比較、平均持續、提示比例＋最近四週每日次數圖 |
| `distribution` | 時段（清晨／上午／下午／傍晚／夜間）與情境分布；Isolation Forest 找異常日 |
| `search_knowledge` | 知識卡 TF-IDF 檢索，回傳卡片全文與出處 |
| `weekly_report` | 週報 Markdown＋圖＋PDF |

期間參數：`this_week`（紀錄最後一天往前 7 天）、`last_week`、`last_4_weeks`。

失敗處理：Gemini 呼叫失敗（網路、額度、key 錯誤）→ 自動改用離線模式並在回答開頭註明；工具呼叫丟出 `TypeError`／`ValueError`（名稱或參數錯誤）→ 把錯誤回傳給模型讓它修正，不中斷（工具內部的程式錯誤若剛好是這兩種例外，也會被當成參數錯誤）；其他例外不會被當成 Gemini 失敗而隱藏。

### 4.5 知識庫（`src/knowledge.py`、`knowledge/`）

見 §7。

### 4.6 Dashboard（`app/`、`src/dashboard/`）

Streamlit 每次互動都重跑頁面腳本，所以即時串流放在 `src.dashboard.live.LiveMonitor` 的背景執行緒中執行 `run_demo`（與 CLI 同一條管線），頁面每 0.5 秒用 `st.fragment(run_every=…)` 讀一次快照。波形取自 `run_demo` 的 `observe` 掛勾，不另存原始樣本。`src.dashboard.history` 把資料庫整理成表格（提示「正確／誤報」沿用 ADR 0002 的事件層級規則）。圖表用 Altair，都有 hover 提示。

| 頁面 | 檔案 | 內容 |
|---|---|---|
| 即時監測 | `app/views/live_view.py` | 最近 10 秒腳踝三軸波形、平滑後機率與門檻、目前狀態、提示紀錄、延遲 p50／p95／max；可中途停止 |
| 事件歷史 | `app/views/history_view.py` | 即時 Demo 各 session 的提示判定與機率曲線；模擬 4 週照護紀錄的每日次數、時段與情境分布 |
| 照護者對話 | `app/views/chat_view.py` | 5 個示範問題＋自由輸入；可展開看 Agent 呼叫的工具與參數 |
| 週報 | `app/views/report_view.py` | 產生本週週報，顯示全文與圖，下載 PDF／Markdown |
| 實驗結果 | `app/views/results_view.py` | 讀 `results/`：Baseline 表、各受試者表、Confusion Matrix、Feature Importance、參數分析 |

## 5. Data

### 5.1 資料集

- **Daphnet Freezing of Gait**（UCI Machine Learning Repository，CC BY 4.0，DOI 10.24432/C56K78；Roggen & Plotnik, 2010，資料收集見 Bächlin et al., 2010）：10 位巴金森氏症患者在實驗室內執行行走任務，64 Hz，腳踝／大腿／軀幹三軸加速度（單位 mg）。標註 0＝非實驗時段、1＝無凍結、2＝凍結。S04、S10 沒有凍結事件。
- **只用腳踝 3 軸**（最接近鞋墊的位置），丟棄標註 0。
- 處理後：**35,545 個視窗，其中 3,451 個為 FoG**（約 9.7%）。

### 5.2 資料流

```
UCI zip ──fetch_dataset──▶ data/raw/（SHA-256 驗證）
   └─load_all──▶ 樣本表（腳踝三軸、fog、subject/run/segment）
        └─extract_windows──▶ data/processed/features.csv（每列一個視窗，28 特徵＋標籤）
             └─experiments.run_all──▶ results/（表與圖）、models/fog_detector.joblib
                  └─src.stream.demo（重播 data/raw）──▶ data/events.db：sessions / windows / cues
src.agent.simulate ──▶ data/events.db：fog_log（模擬 4 週）
   └─Toolbox 讀取 ──▶ Agent 回答、reports/weekly_report_<日期>.md／.pdf
```

`data/raw/`、`data/processed/`、`data/events.db`、`models/`、`reports/` 都不進 git，用上面的指令重新產生；`results/` 進 git，作為論文與簡報數字的依據。

### 5.3 特徵表 `data/processed/features.csv`

視窗 2 秒（128 樣本）、步長 0.5 秒。

| 欄位 | 說明 |
|---|---|
| `subject`, `run`, `segment` | 受試者、錄製段、連續片段編號 |
| `t_start_s` | 視窗起點（該 run 的時間軸，秒） |
| `fog_fraction`, `label` | 凍結樣本比例；`label = fog_fraction ≥ 0.5`（ADR 0001） |
| `{mean,std,kurtosis}_{ch}` | 統計量 |
| `power_loco_{ch}`, `power_freeze_{ch}` | 0.5–3 Hz（行走節律）、3–8 Hz（凍結時抖動）頻帶功率 |
| `power_total_{ch}` | 0.5–8 Hz 總功率（區分靜止站立與凍結，Bächlin et al., 2010） |
| `freeze_index_{ch}` | Freeze Index（Moore et al., 2008）= 3–8 Hz 功率 ÷ 0.5–3 Hz 功率 |

`{ch}` 為 `fwd`（前後）、`vert`（垂直）、`lat`（左右）、`mag`（三軸向量長度），共 4 × 7 = 28 個特徵。頻譜以去均值、Hann 窗後的 FFT 計算。

### 5.4 事件資料庫 `data/events.db`

| 表 | 寫入者 | 內容 |
|---|---|---|
| `sessions` | 即時 Demo | 受試者、倍速、傳輸方式、提示方式、起訖時間、視窗數、提示數、延遲 p50／p95／max |
| `windows` | 即時 Demo | 每個視窗：時間（錄製時間軸）、機率、平滑後機率、警報、真實凍結比例、延遲 |
| `cues` | 即時 Demo | 每次提示：觸發視窗結束時間與實際時間、延遲、警報持續到何時、是否碰到真實凍結（否＝誤報） |
| `fog_log` | `src.agent.simulate` | 模擬照護紀錄：時間、情境、持續秒數、是否有提示、`source = 'simulated'` |

**照護紀錄為什麼是模擬的**：虛擬鞋墊以倍速重播數分鐘資料，形成不了一週的日期與時段；Daphnet 也沒有情境標註。因此以固定 seed 產生 4 週事件：每天 Poisson(5) 次；清晨與傍晚較多（藥效消退時段，知識卡 03）；情境依知識卡 02 的誘因（轉身 30%、通過門口 20%、起步 20%…，比例是假設）；持續時間對數常態（中位數約 5 秒）；76.4% 有提示（實驗中完整系統的事件層級偵測率）；最後一週放一天異常日（Poisson(14) 次、持續較久）。**Agent 只讀 `fog_log`**，所有回答與週報都標明是模擬資料。

## 6. AI / Analytics

### 6.1 偵測模型

| 方法 | 設定 |
|---|---|
| Freeze Index 門檻法 | `freeze_index_vert > a` 且 `power_total_vert > b`；a、b 在每一折的訓練受試者上以 grid search 取最佳 F1 |
| Logistic Regression | 全部 28 個特徵先取 signed log（頻帶功率跨好幾個數量級）→ 標準化 → LR，`class_weight="balanced"` |
| Random Forest | 200 棵樹、`min_samples_leaf=5`、`class_weight="balanced_subsample"` |
| **完整系統**：RF＋平滑 | RF 機率的 4 視窗（2 秒）因果移動平均 ≥ 0.5 才警報 |

選 Random Forest 的理由：不需要特徵縮放、能處理頻帶功率跨好幾個數量級的分布、可輸出 feature importance 供解釋，且推論一個視窗約 10 ms，符合即時要求。依 spec 不自訓深度學習。

平滑必須是**因果的**（只用目前與之前的視窗），才能在鞋墊上重現；預設 k = 4、門檻 0.5 在看結果前就決定，參數分析只呈現取捨，不回頭挑最佳值當主結果（ADR 0002）。

### 6.2 驗證與指標（ADR 0002）

- **Leave-One-Subject-Out**：每位受試者都由沒看過他的資料的模型預測。固定 seed = 42，RF 單執行緒預測避免最後一位元差異。
- **合併指標**：把所有受試者的 TP/FP/TN/FN、事件數、誤報數、監測時數相加後再算比率。S04、S10 沒有凍結，不影響 sensitivity，但他們的誤判計入 specificity、precision、F1 與誤報率（排除會偏樂觀）。
- **事件層級**：同一片段內含凍結樣本的連續視窗為一段，至少含一個 `label = 1` 視窗才算事件；事件起點由 `fog_fraction` 回推。**偵測延遲**＝事件內第一個警報視窗的結束時間 − 事件起點。**誤報**＝完全沒碰到凍結的一次連續警報，不論長短；每小時誤報＝誤報數 ÷ 監測時數。
- 指標：Sensitivity、Specificity、Precision、F1（視窗層級）；Event sensitivity、偵測延遲中位數／平均、每小時誤報（事件層級）。

### 6.3 照護者端的分析

- **統計**（`event_stats`、`distribution`）：pandas 計算次數、前期比較、平均持續、提示比例、時段與情境分布。
- **異常日**：以最近 28 天的每日（次數、平均持續秒數）訓練 Isolation Forest，異常分數 ≥ 0.7 且次數或持續時間高於中位數才列為異常日；28 天中有凍結的日子少於 14 天時不判斷。0.7 的依據：Liu et al. (2008) 指出分數接近 1 為明確異常、約 0.5 表示沒有明顯異常；sklearn 預設的 0.5 在 28 天的小樣本中會標出普通的日子。

## 7. Domain Knowledge

### 7.1 領域知識如何進入系統設計

| 領域知識 | 設計上的對應 |
|---|---|
| 凍結時腿部出現 3–8 Hz 的抖動，正常行走在 0.5–3 Hz（Moore et al., 2008） | Freeze Index 與兩個頻帶功率特徵；FI 門檻法作為 baseline |
| 靜止站立的 Freeze Index 也可能很高，需以總功率排除（Bächlin et al., 2010） | `power_total` 特徵與門檻法的第二個門檻 |
| 持續的節律提示會習慣化；按需提示較好 | 只在警報**開始**時提示一次，不在警報期間持續提示 |
| 凍結多發生在轉身、門口、起步、狹窄空間、雙重任務，與藥效消退（off 期）有關 | 模擬照護紀錄的情境與時段分布；`distribution` 工具 |
| 聽覺、視覺、觸覺提示各有證據 | 提示方式可選震動或語音 |
| 凍結增加可能代表藥效或病情變化，應回診 | 出現異常日時 Agent 自動檢索「何時回診」卡 |
| 系統不能取代醫療判斷 | 醫療問題與週報自動附免責聲明 |

### 7.2 知識卡與檢索

`knowledge/` 有 14 張繁中 Markdown 知識卡：

| # | 主題 | # | 主題 |
|---|---|---|---|
| 01 | FoG 定義 | 08 | 按需提示 |
| 02 | 凍結觸發情境 | 09 | 跌倒風險 |
| 03 | 藥效與凍結 | 10 | 運動與物理治療 |
| 04 | Freeze Index 偵測 | 11 | 居家防跌 |
| 05 | 聽覺提示 | 12 | 何時回診 |
| 06 | 視覺提示 | 13 | 凍結問卷與紀錄 |
| 07 | 觸覺提示 | 14 | 系統限制 |

- **卡片格式**：開頭 `---` 區塊寫 `id`、`title`、`tags`（逗號分隔）、`medical`（`yes` 表示引用時附醫療免責），接著內文，最後 `## 出處` 下每個 `- ` 項目為一筆出處。
- **出處查證**：所有 DOI 已在 2026-12-14 以 Crossref／DataCite 核對書目，內容對照 PubMed 摘要；查不到的文獻不收錄。
- **檢索**（`KnowledgeBase.search`）：TF-IDF＋cosine similarity。中文用字元 bigram（去掉含虛字的 bigram，不需要斷詞套件）、英文用小寫單字；標題與 tags 權重加倍。分數低於第一名 30% 的卡片不回傳，避免引用不相關的卡。
- **驗證**：7 個照護者問題要求前 3 名都是相關卡片；虛字表、30% 門檻與卡片 tags 是看著這組問題調整的，因此另有 7 個保留問題（調整完才寫、只跑一次），全部第一次就把目標卡排進前 3 名（`tests/test_knowledge.py`）。

依 spec 不使用 Vector DB：14 張卡的規模下 TF-IDF 已足夠，且可解釋、無外部服務。

## 8. Algorithm

### Algorithm 1：即時凍結偵測與提示（`src/stream/live.py` `LiveDetector`）

```text
Algorithm 1: Live FoG Detection and Cueing
Input : sample stream s_1, s_2, ... (ankle acc 3 axes, 64 Hz), trained model M,
        window N = 128, step H = 32, smoothing k = 4, threshold θ = 0.5
Output: per-window decision (p, p̄, alarm, cue)

01: buffer ← empty; smoother ← empty queue of length k; alarm_on ← false; seen ← 0
02: for each sample s arriving from the MQTT bus do
03:     if s starts a new segment or time gap > 1.5 / fs then
04:         clear buffer and smoother; alarm_on ← false; seen ← 0
05:     append s to buffer (keep last N); seen ← seen + 1
06:     if seen < N or (seen − N) mod H ≠ 0 then continue
07:     x ← features(buffer)                     ▷ 28 features: stats, band powers, Freeze Index
08:     p ← M.predict_proba(x)                    ▷ Random Forest FoG probability
09:     p̄ ← mean of last k probabilities          ▷ causal smoothing
10:     alarm ← (p̄ ≥ θ)
11:     cue ← alarm and not alarm_on              ▷ cue once at alarm onset (avoid habituation)
12:     alarm_on ← alarm
13:     if cue then emit vibration / voice cue
14:     store decision and latency (sensed → decided) in events.db
15: end for
```

### Algorithm 2：照護者 Agent（`src/agent/agent.py`、`src/agent/llm.py`）

```text
Algorithm 2: Caregiver Agent
Input : caregiver question Q, toolbox T (query_events, event_stats, distribution,
        search_knowledge, weekly_report), optional Gemini API key
Output: answer R with sources and (if medical) disclaimer

01: if GEMINI_API_KEY is set then L ← GeminiLLM else L ← OfflineLLM
02: if L is Gemini then
03:     contents ← [Q]
04:     repeat at most 5 rounds
05:         response ← Gemini(contents, tool declarations of T)
06:         if response has no function calls then text ← response.text; break
07:         for each requested call (name, args) do
08:             try result ← T.call(name, args); record call
09:             catch invalid name/args: result ← error message   ▷ model corrects itself
10:         append results to contents
11:     on provider failure: L ← OfflineLLM; go to 12 and note the fallback
12: else                                               ▷ offline planner
13:     if Q asks for a report then calls ← [weekly_report]
14:     else calls ← tools whose keyword pattern matches Q (period, context, limit parsed from Q)
15:     if no tool matched then calls ← [search_knowledge(Q)]
16:     run calls on T
17:     if any result has anomaly days and no knowledge was searched then
18:         also run search_knowledge("when to see a doctor")
19:     text ← summaries of the results
20: sources ← unique sources of all called tools
21: medical ← Q has medical words or a cited card is medical or a report was made
22: R ← text + sources + (disclaimer if medical)
23: return R
```

### Algorithm 3：LOSO 評估（`src/evaluation.py`、`experiments/run_all.py`）

```text
Algorithm 3: Leave-One-Subject-Out Evaluation
Input : window table W (features, label, fog_fraction, subject), detector D, k, θ
Output: pooled window-level and event-level metrics

01: for each subject u in W do
02:     train D on windows of all subjects ≠ u (thresholds of the FI rule tuned here too)
03:     P_u ← D.predict_proba(windows of u)
04: for each contiguous segment g do
05:     alarms_g ← (causal_moving_average(P_g, k) ≥ θ)
06: count TP, FP, TN, FN per subject; pool over subjects
07: events ← runs of windows with fog_fraction > 0 containing ≥ 1 window with label 1
08: for each event e: latency_e ← end of first alarmed window in e − onset(e), or missed
09: false alarms ← runs of alarmed windows that touch no freezing sample
10: return sensitivity, specificity, precision, F1, event sensitivity, latency, false alarms / hour
```

## 9. Implementation Mapping

| 模組（§3.1） | 功能 | 檔案 | 測試 |
|---|---|---|---|
| ② Input（感測） | 虛擬鞋墊重播 | `src/stream/insole.py` | `tests/test_demo_stream.py` |
| ② Input（提問） | Chat、CLI | `app/views/chat_view.py`、`src/agent/__main__.py` | `tests/test_dashboard_app.py` |
| ③ Planner & Reasoning Agent | 選工具、多步呼叫、出處與免責 | `src/agent/agent.py`、`src/agent/llm.py` | `tests/test_caregiver_agent.py`、`tests/test_llm_adapter.py` |
| ④ Data Acquisition | 資料集下載與讀取 | `src/daphnet.py`、`src/build_features.py` | `tests/test_fetch_dataset.py`、`tests/test_load_recording.py` |
| ④ Data Acquisition | MQTT／queue 傳輸、封包 | `src/stream/bus.py`、`src/stream/messages.py` | `tests/test_bus.py` |
| ④ Data Acquisition | 事件資料庫 | `src/stream/store.py`、`src/agent/fog_log.py` | `tests/test_event_store.py` |
| ⑤ Analytics Engine | 視窗特徵、Freeze Index | `src/features.py` | `tests/test_extract_windows.py`、`tests/test_freeze_index.py` |
| ⑤ Analytics Engine | 偵測器、平滑 | `src/detection.py` | `tests/test_freeze_index_threshold.py`、`tests/test_smoother.py` |
| ⑤ Analytics Engine | 即時偵測 | `src/stream/live.py` | `tests/test_live_detector.py` |
| ⑤ Analytics Engine | LOSO 評估、實驗 | `src/evaluation.py`、`experiments/run_all.py`、`experiments/figures.py` | `tests/test_evaluate.py`、`tests/test_loso.py` |
| ⑤ Analytics Engine | 照護統計、Isolation Forest | `src/agent/tools.py` | `tests/test_agent_tools.py` |
| ⑥ Domain Knowledge | 知識卡、TF-IDF 檢索 | `knowledge/*.md`、`src/knowledge.py` | `tests/test_knowledge.py` |
| ⑦ Decision | 即時 cue | `src/stream/live.py`、`src/stream/cues.py`、`src/stream/demo.py` | `tests/test_demo_stream.py` |
| ⑦ Decision | 建議、週報 | `src/agent/tools.py`、`src/agent/report.py` | `tests/test_weekly_report.py` |
| ⑧ Output | Dashboard | `app/main.py`、`app/views/*.py`、`app/charts.py`、`src/dashboard/*.py` | `tests/test_dashboard_app.py`、`tests/test_live_monitor.py`、`tests/test_dashboard_history.py` |
| — | 環境 | `requirements.txt`、`requirements-lock.txt`、`.env.example` | `tests/test_environment.py` |

設計決定紀錄：`docs/adr/0001-window-labelling.md`（視窗標籤多數決）、`docs/adr/0002-evaluation-protocol.md`（LOSO、事件層級指標、平滑）。

### 如何繼續開發

- **換模型**：在 `make_detector` 加一個名稱，`experiments/run_all.py` 的 `BASELINES` 加一列，重跑實驗；最終模型由 `run_all` 存成 `models/fog_detector.joblib`，即時串流自動讀取。
- **加特徵**：改 `src/features.py` 的 `_channel_features`，批次與即時共用同一份計算。
- **換 LLM 供應商**：在 `src/agent/llm.py` 寫一個有 `mode` 與 `run(question, toolbox)` 的類別，並在 `make_llm` 選用。
- **加工具**：在 `Toolbox` 加方法並登記到 `TOOL_SPECS`（Gemini 的 function declaration）與 `_INTENTS`（離線關鍵字）。
- **加知識卡**：照 §7.2 格式在 `knowledge/` 新增檔案，跑 `tests/test_knowledge.py` 確認檢索沒有退步。
- **接真實硬體**：讓裝置把同格式封包發到 MQTT topic `parkinsonstep/insole/imu`，以 `--external-broker` 連線。

## 10. How to Run

完整步驟見 [README.md](README.md)。摘要：

```bash
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.build_features   # 下載 Daphnet、算特徵
.venv\Scripts\python -m experiments.run_all  # 全部實驗 → results/、models/
.venv\Scripts\streamlit run app/main.py      # Dashboard
.venv\Scripts\python -m pytest               # 測試
```

## 11. Results

以下數字由 `python -m experiments.run_all` 產生（`results/summary.md`），重跑結果相同。

### 11.1 四組 Baseline（LOSO 合併）

| 方法 | Sensitivity | Specificity | Precision | F1 | Event sens. | 延遲中位數 (s) | 誤報／小時 |
|---|---|---|---|---|---|---|---|
| FI threshold | 0.539 | 0.892 | 0.349 | 0.424 | 0.928 | 0.453 | 192.1 |
| Logistic Regression | 0.757 | 0.806 | 0.295 | 0.425 | 0.981 | 0.344 | 243.0 |
| Random Forest | 0.432 | 0.950 | 0.480 | 0.455 | 0.904 | 0.703 | 88.5 |
| **RF + smoothing** | 0.425 | **0.961** | **0.540** | **0.476** | 0.764 | 1.312 | **30.1** |

解讀：

- 完整系統的 F1、Specificity、Precision 最高，**每小時誤報從 RF 的 88.5 次降到 30.1 次**（門檻法 192 次、LR 243 次）。對使用者而言誤報就是錯誤的震動，這是選它當完整系統的主因。
- 代價是事件偵測率由 0.904 降為 0.764、延遲中位數由 0.70 秒增為 1.31 秒：平滑需要連續幾個視窗都偏高才警報。
- LR 與門檻法的事件偵測率雖高，但誤報次數高到不實用。
- 視窗層級 sensitivity 只有 0.43，但事件層級有 76% 的凍結至少被提示一次；提示的目的是「幫患者跨出第一步」，事件層級較貼近實際效用。

### 11.2 參數分析（取捨，不用來挑主結果）

| 參數 | 觀察 |
|---|---|
| 平滑長度 1 → 12 視窗 | 誤報／小時 88.5 → 6.9，事件偵測率 0.904 → 0.524，延遲中位數 0.70 → 2.14 秒；F1 在 3–4 視窗最高（0.475–0.476） |
| 機率門檻 0.1 → 0.9 | 門檻 0.35 時 F1 最高（0.547，事件偵測率 0.933、誤報 58.4 次／小時）；預設 0.5 誤報約一半 |
| 視窗長 1 → 4 秒 | 2 秒 F1 最高（0.476）；更長視窗誤報較少但延遲增加（4 秒時中位數 2.59 秒） |

### 11.3 各受試者差異

受試者間差異大：S01、S03 的 sensitivity 約 0.77–0.78，S02、S06、S08 只有 0.18–0.26；S04、S10（無凍結）的 specificity 為 0.999。凍結型態因人而異，未見過的患者泛化有限（§12）。

### 11.4 Feature Importance

最終 RF 前五名：`mean_fwd`（0.084）、`freeze_index_vert`（0.074）、`kurtosis_vert`（0.069）、`kurtosis_mag`（0.069）、`freeze_index_fwd`（0.065）。Freeze Index 類特徵名列前茅，與領域知識一致；`mean_fwd` 居首可能反映感測器姿態（傾斜）而非步態本身，值得在 Future Work 檢查。

### 11.5 即時延遲

即時 Demo 每個視窗都記錄端到端延遲，結束時印出 p50／p95／max。2026-12-14 在乾淨環境以 `python -m src.stream.demo --subject S01 --speed 10`（3 分鐘資料、MQTT）實跑：357 個視窗、3 次提示（都碰到真實凍結），延遲 p50 8.1 ms、p95 10.0 ms、max 37.0 ms，遠低於 1 秒要求。這量的是系統處理延遲（封包累積＋傳輸＋特徵＋推論），不包含演算法本身的偵測延遲（§11.1 的 1.31 秒）。

圖：`results/baselines.png`、`confusion_matrices.png`、`feature_importance.png`、`sweep_{window,smoothing,threshold}.png`；Dashboard「實驗結果」頁也會顯示。

## 12. Limitations

**資料與實驗**

- Daphnet 只有 10 位患者、實驗室情境；LOSO 結果顯示受試者間差異大，不能宣稱能泛化到一般患者。
- 只用腳踝加速度模擬鞋墊，沒有足底壓力（Daphnet 沒有）。
- 視窗層級 sensitivity 0.43、每小時約 30 次誤報，離臨床可用仍有距離。
- 「預警」只做到凍結後盡快偵測（中位數 1.3 秒），不是凍結前預測。
- 參數分析與主結果用同一批 LOSO 資料；主結果的參數在看結果前固定，但沒有獨立的測試集。

**系統**

- 沒有實體硬體：「即時」是重播資料，延遲是在單機上量測，未包含藍牙／無線傳輸與真實震動馬達。
- MQTT 使用 QoS 0、本機 broker，沒有驗證、加密與斷線重連設計。
- 照護紀錄（`fog_log`）是模擬資料，週報與統計只示範流程，不代表任何真實患者。
- 離線規則只認得「這週／上週／最近四週」（「上上週」會被當成上週）；含「提示」等知識詞的問題一定會檢索知識卡。
- Gemini 模式的回答品質未做系統性評估；數字由工具計算，但措辭由模型產生。
- 沒有真實患者或照護者的使用者測試。
- Dashboard 畫面外觀與真實資料下的完整操作沒有自動測試。

**Future Work**：足底壓力感測、凍結前預測、實體 ESP32 鞋墊與震動馬達、個人化（以少量患者資料微調）、深度學習模型、照護者使用者研究。

## References

- M. Bächlin et al., "Wearable Assistant for Parkinson's Disease Patients With the Freezing of Gait Symptom," *IEEE Trans. Inf. Technol. Biomed.*, 14(2), 436–446, 2010. https://doi.org/10.1109/TITB.2009.2036165
- S. T. Moore, H. G. MacDougall, W. G. Ondo, "Ambulatory monitoring of freezing of gait in Parkinson's disease," *J. Neurosci. Methods*, 167(2), 340–348, 2008. https://doi.org/10.1016/j.jneumeth.2007.08.023
- F. T. Liu, K. M. Ting, Z.-H. Zhou, "Isolation Forest," *ICDM*, 2008. https://doi.org/10.1109/ICDM.2008.17
- D. Roggen, M. Plotnik, Daphnet Freezing of Gait [Dataset], UCI Machine Learning Repository, 2010. https://doi.org/10.24432/C56K78
- 知識卡的文獻出處列於各卡片 `## 出處`。
