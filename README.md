# ParkinsonStep

巴金森氏症步態凍結（FoG）即時偵測與提示代理人。

## 快速開始

```bash
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.build_features   # 下載 Daphnet → data/processed/features.csv
.venv\Scripts\python -m experiments.run_all  # 全部實驗 → results/、models/fog_detector.joblib
.venv\Scripts\python -m src.stream.demo --subject S01 --speed 10   # 虛擬鞋墊即時 Demo → data/events.db
.venv\Scripts\python -m src.agent --demo   # 照護者 Agent 回答 5 個示範問題（無 API key 也能跑）
.venv\Scripts\streamlit run app/main.py      # Dashboard（即時監測、事件歷史、照護者對話、週報、實驗結果）
.venv\Scripts\python -m pytest
```

## 資料

- **資料集**：Daphnet Freezing of Gait，UCI Machine Learning Repository
  - 頁面：https://archive.ics.uci.edu/dataset/245/daphnet+freezing+of+gait
  - 下載：https://archive.ics.uci.edu/static/public/245/daphnet+freezing+of+gait.zip（SHA-256 `27c6173b…c39399`，下載腳本會驗證）
  - DOI：https://doi.org/10.24432/C56K78
- **授權**：Creative Commons Attribution 4.0 International（CC BY 4.0）。
- **引用**（資料集作者要求）：M. Bächlin, M. Plotnik, D. Roggen, I. Maidan, J. M. Hausdorff, N. Giladi, G. Tröster, "Wearable Assistant for Parkinson's Disease Patients With the Freezing of Gait Symptom," *IEEE Trans. Inf. Technol. Biomed.*, 14(2), pp. 436–446, 2010.
- 原始資料下載到 `data/raw/`、特徵表輸出到 `data/processed/`，兩者都不進 git。

## 特徵表 `data/processed/features.csv`

每列一個視窗（預設 2 秒、步長 0.5 秒，只用腳踝三軸，已丟棄標註 0）。

| 欄位 | 說明 |
|---|---|
| `subject`, `run`, `segment` | 受試者、錄製段、連續片段編號 |
| `t_start_s` | 視窗起點（該 run 的時間軸，秒） |
| `fog_fraction`, `label` | 凍結樣本比例；`label = fog_fraction ≥ 0.5`（見 `docs/adr/0001-window-labelling.md`） |
| `{mean,std,kurtosis}_{ch}` | 統計量 |
| `power_loco_{ch}`, `power_freeze_{ch}` | 0.5–3 Hz、3–8 Hz 頻帶功率 |
| `power_total_{ch}` | 0.5–8 Hz 總功率（區分靜止站立與凍結，Bächlin et al., 2010） |
| `freeze_index_{ch}` | Freeze Index（Moore et al., 2008）= 3–8 Hz 功率 ÷ 0.5–3 Hz 功率 |

`{ch}` 為 `fwd`（前後）、`vert`（垂直）、`lat`（左右）、`mag`（三軸向量長度）。加速度單位為 mg（資料原始單位）。

## 實驗 `python -m experiments.run_all`

一行跑完四組 Baseline（Freeze Index 門檻法、Logistic Regression、Random Forest、RF＋因果平滑）的 Leave-One-Subject-Out 評估與參數分析（視窗長、平滑長度、機率門檻），固定 seed，重跑結果相同。評估規則見 `docs/adr/0002-evaluation-protocol.md`。

| 輸出 | 內容 |
|---|---|
| `results/summary.md` | 所有結果表（Markdown） |
| `results/baselines.csv`, `per_subject.csv` | 四組 Baseline 合併指標、各受試者指標 |
| `results/sweep_{window,smoothing,threshold}.csv` | 參數分析 |
| `results/feature_importance.csv` | 最終 RF 模型的 feature importance |
| `results/*.png` | 對應的圖 |
| `models/fog_detector.joblib` | 以全部受試者訓練的最終偵測器（模型、特徵欄位、視窗、門檻、平滑長度），供即時串流使用；不進 git |

## 虛擬鞋墊即時 Demo `python -m src.stream.demo`

沒有實體硬體：以 64 Hz 重播一位受試者的 Daphnet 腳踝資料（可加速），經 MQTT 送進偵測端；偵測到凍結的瞬間觸發模擬提示，所有判斷與提示寫入 SQLite。LLM 不在這條即時迴路中。

```
虛擬鞋墊（重播，每 8 個樣本一包） → MQTT（內嵌 amqtt broker；失敗時退回 in-process queue）
  → 滑動視窗 2 s／步長 0.5 s → 特徵 → Random Forest → 平滑 4 視窗 → 門檻 0.5
  → 警報開始的那一個視窗觸發 cue（震動或語音，console 模擬） → data/events.db
```

| 參數 | 預設 | 說明 |
|---|---|---|
| `--subject` | `S01` | 受試者 S01–S10 |
| `--speed` | `1` | 播放倍速；1 = 真實時間 |
| `--minutes` | `3` | 播放幾分鐘的資料；`0` = 全部 |
| `--start` | 第一次凍結前 30 秒 | 起點（秒） |
| `--cue` | `vibration` | `vibration` 或 `voice` |
| `--queue` | — | 不用 MQTT，直接用 in-process queue |
| `--external-broker` | — | 連到已在 `--host:--port` 執行的 broker，不啟動內嵌 broker |

**端到端延遲**＝視窗最後一個樣本「被量測」的時間 → 偵測判斷完成（有 cue 的視窗則算到 cue 發出），包含封包累積、MQTT 傳輸、特徵與推論。每個視窗都記錄，結束時印出 p50／p95／max 並與 1 秒要求比較。超過 20 倍速時，視窗會排隊等推論，量到的延遲反映的是倍速，不是系統本身（程式會提示）。

傳輸中掉了封包（MQTT QoS 0）時，偵測端看到時間不連續，會像換片段一樣重新開始視窗與平滑，不會把缺口兩側拼成同一個視窗。

**事件資料庫 `data/events.db`**（不進 git；`src.stream.store.EventStore` 讀寫）

| 表 | 內容 |
|---|---|
| `sessions` | 每次 Demo：受試者、倍速、傳輸方式、提示方式、起訖時間、視窗數、提示數、延遲 p50／p95／max |
| `windows` | 每個視窗：時間（錄製時間軸）、機率、平滑後機率、警報、真實凍結比例、延遲 |
| `cues` | 每次提示（一段警報一次）：觸發視窗的結束時間（錄製時間軸 `t_end_s`）與實際時間、延遲、警報持續到何時、是否碰到真實凍結（否＝誤報，定義同 ADR 0002） |

## 知識卡與檢索 `python -m src.knowledge "問題"`

`knowledge/` 有 14 張繁中 Markdown 知識卡（FoG 定義與觸發情境、藥效、偵測、聽覺／視覺／觸覺提示與按需提示、跌倒風險、運動、居家防跌、何時回診、凍結紀錄、系統限制）。照護者 Agent 以 TF-IDF＋cosine similarity 檢索，回答時附上卡片出處。

```bash
.venv\Scripts\python -m src.knowledge "鞋墊的震動提示有用嗎？"   # 前 3 名卡片與出處
```

- **卡片格式**：開頭 `---` 區塊寫 `id`、`title`、`tags`（逗號分隔）、`medical`（`yes` 表示引用時要附醫療免責聲明），接著是內文，最後 `## 出處` 下每個 `- ` 項目是一筆出處。
- **出處查證**：所有 DOI 已在 2026-12-14 用 Crossref／DataCite 核對書目資料，卡片內容也已對照 PubMed 摘要；查不到的文獻不收錄。
- **檢索**（`src.knowledge.KnowledgeBase`）：中文用字元 bigram（去掉含虛字的 bigram，不需要斷詞套件），英文用小寫單字；標題與 tags 權重加倍。分數低於第一名 30% 的卡片視為只碰到不相關的字，不回傳，避免 Agent 引用不相關的卡片。
- **測試**（`tests/test_knowledge.py`）：7 個照護者問題要求前 3 名都是相關卡片；虛字表、30% 門檻與「居家安全」卡的 tags 是看著這組問題調整的，因此另寫 7 個保留問題（調整完成後才寫、只跑一次、未再修改），全部在第一次執行就把目標卡片排進前 3 名。

## 照護者 Agent `python -m src.agent`

照護者／物理治療師用自然語言提問，Agent 判斷意圖、選工具、取得數字與知識卡，再組成回答。LLM 只負責理解與措辭；數字由工具計算，**出處與醫療免責聲明由程式附上**，不依賴模型輸出。

```bash
.venv\Scripts\python -m src.agent "這週凍結了幾次？跟上週比呢？"
.venv\Scripts\python -m src.agent --demo     # 5 個示範問題
.venv\Scripts\python -m src.agent --report   # 本週週報 → reports/weekly_report_<日期>.md／.pdf（含圖）
.venv\Scripts\python -m src.agent.simulate   # 重新產生 4 週模擬照護紀錄（可加 --end YYYY-MM-DD、--seed）
```

**兩種模式**（`src/agent/llm.py`，同一個 adapter 介面，可替換供應商）

| 模式 | 何時 | 怎麼選工具、怎麼回答 |
|---|---|---|
| 離線（預設） | 沒有 `GEMINI_API_KEY` | 關鍵字規則選工具（一個問題可觸發多個工具），回答＝工具摘要；統計結果有異常日時，再檢索「何時回診」知識卡給建議 |
| Gemini | `.env` 有 `GEMINI_API_KEY` | `google-genai` function calling，最多 5 輪多步呼叫；模型名稱由 `GEMINI_MODEL` 設定（空白＝`gemini-2.5-flash`） |

Gemini 呼叫失敗（網路、額度、key 錯誤）時自動改用離線模式回答並註明；工具名稱或參數錯誤會回傳給模型修正，不會中斷。程式本身的錯誤不會被當成 Gemini 失敗而隱藏。

離線規則的限制：只認得「這週／上週／最近四週」（「上上週」會被當成上週）；含「提示」等知識詞的問題一定會檢索知識卡。

**工具**（`src/agent/tools.py`）

| 工具 | 內容 |
|---|---|
| `query_events` | 事件明細（時間、情境、持續秒數、是否有提示），可依情境篩選 |
| `event_stats` | 次數、與前一期比較、平均持續時間、提示比例＋最近四週每日次數圖（PNG，存到 `reports/`） |
| `distribution` | 時段（清晨／上午／下午／傍晚／夜間）與情境分布；Isolation Forest 找異常日 |
| `search_knowledge` | 知識卡 TF-IDF 檢索（見上節），回傳卡片全文與出處 |
| `weekly_report` | 週報 Markdown＋每日次數圖、時段／情境圖＋PDF（matplotlib，嵌入微軟正黑體） |

期間參數：`this_week`（紀錄最後一天往前 7 天）、`last_week`、`last_4_weeks`。

**照護紀錄是模擬資料**（`src/agent/fog_log.py`，`data/events.db` 的 `fog_log` 表；Agent 只讀這張表，不讀即時 Demo 寫入的 `cues`／`windows`）：虛擬鞋墊 Demo 以倍速重播數分鐘資料，無法形成一週的日期與時段，Daphnet 也沒有情境標註，因此以固定 seed 產生 4 週事件：每天 Poisson(5) 次、清晨與傍晚較多（藥效消退時段）、情境依知識卡 02 的誘因、持續時間對數常態（中位數約 5 秒）、76.4% 有提示（實驗中事件層級偵測率），並在最後一週放一天異常日（Poisson(14) 次、持續較久）。所有回答與週報都標明為模擬資料。

**異常日**：以最近 28 天的每日（次數、平均持續秒數）訓練 Isolation Forest，異常分數 ≥ 0.7（Liu et al., 2008：接近 1 為明確異常，約 0.5 表示沒有明顯異常；sklearn 預設的 0.5 在 28 天的小樣本中會標出普通的日子）且次數或持續時間高於中位數才列為異常日；紀錄少於 14 天時不判斷。

**免責聲明**：問題含醫療詞（藥、醫、回診、治療、復健、症狀、跌倒、病），引用了 `medical: yes` 的知識卡，或產生週報時，回答末尾附「不能取代醫師或物理治療師的專業判斷」。

**測試**：`tests/test_agent_tools.py`（工具計算）、`tests/test_caregiver_agent.py`（離線模式 5 個示範問題選對工具、附出處與免責）、`tests/test_llm_adapter.py`（有無 key 的切換；以假的 Gemini client 測 function calling 迴圈與失敗退回）、`tests/test_weekly_report.py`（週報內容、圖與 PDF）。

## Dashboard `streamlit run app/main.py`

繁體中文介面，左側選頁面。不需要硬體或 API key（沒有 `GEMINI_API_KEY` 時照護者對話用離線模式）。需要先跑過 `src.build_features` 與 `experiments.run_all`（即時監測要用原始資料與 `models/fog_detector.joblib`；缺少時頁面會提示該跑哪個指令）。

| 頁面 | 內容 |
|---|---|
| 即時監測 | 選受試者、倍速、播放分鐘、提示方式（震動／語音）、傳輸（MQTT／in-process queue），按「開始」：最近 10 秒腳踝三軸波形、平滑後凍結機率與門檻、目前狀態（步態正常／偵測到凍結正在提示）、提示紀錄；結束時顯示延遲 p50／p95／max 是否 < 1 秒。可中途「停止」 |
| 事件歷史 | 「即時 Demo 紀錄」：每個 session 的提示數、正確提示、誤報、延遲，選一個 session 看機率曲線與每次提示的判定；「照護紀錄（模擬 4 週）」：本週次數與上週比較、每日次數圖（本週、異常日另色）、時段與情境分布、最近紀錄 |
| 照護者對話 | 5 個示範問題按鈕＋自由輸入；每個回答附出處、醫療問題附免責聲明，可展開看 Agent 呼叫了哪些工具與參數 |
| 週報 | 產生本週週報（與 `--report` 相同），頁面上顯示全文與圖，可下載 PDF／Markdown |
| 實驗結果 | 四組 Baseline 指標表（讀 `results/baselines.csv`）、各受試者表、Confusion Matrix、Feature Importance、三組參數分析圖 |

**架構**：Streamlit 每次互動都會重跑頁面腳本，所以即時串流放在 `src.dashboard.live.LiveMonitor` 的背景執行緒中執行 `run_demo`（同一條 insole → MQTT → 偵測 → cue → `data/events.db` 管線），頁面每 0.5 秒讀一次快照（`st.fragment(run_every=…)`）。波形取自 `run_demo` 的 `observe` 掛勾，不另存原始樣本。事件歷史的表格由 `src.dashboard.history` 從資料庫整理，提示「正確／誤報」沿用 ADR 0002 的事件層級規則。圖表用 Altair，三軸配色取 dataviz 參考色盤的前三色，灰底為資料集標註的真實凍結（偵測端看不到這個標註），紅線為提示，每張圖都有 hover 提示。

### Demo 劇本（約 5 分鐘）

1. **即時監測**：S01、10 倍速、3 分鐘、震動、MQTT → 開始。約 18 秒播完：看波形在凍結時（灰底）變成高頻抖動、機率越過門檻、狀態轉為「偵測到步態凍結」，右側出現提示紀錄（2026-12-14 實跑 3 次）；結束時顯示延遲遠低於 1 秒。
2. **事件歷史 → 即時 Demo 紀錄**：選剛才的 session，看每次提示是正確或誤報。
3. **事件歷史 → 照護紀錄**：本週次數、每日次數圖中的異常日、時段與情境分布。
4. **照護者對話**：依序按 5 個示範問題（次數與上週比較 → 時段情境與異常日 → 轉身時的紀錄 → 震動提示有沒有用 → 週報），展開「工具」看 Agent 的工具選擇；有 Gemini key 時同一頁改用 Gemini。
5. **週報**：產生本週週報並下載 PDF。
6. **實驗結果**：四組 Baseline 比較、平滑的效果、參數分析。

**測試**：`tests/test_live_monitor.py`（背景串流的快照、中途停止、錯誤回報）、`tests/test_dashboard_history.py`（session 與提示表格的計數與判定）、`tests/test_dashboard_app.py`（Streamlit AppTest 走過劇本的每一頁：即時串流 → 事件歷史 → 1 個示範問題＋1 個自由輸入 → 週報 → 實驗結果，不出錯；用合成資料與替代模型，不需要資料集）。畫面外觀與真實資料下的完整操作沒有自動測試。
