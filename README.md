# ParkinsonStep

巴金森氏症步態凍結（FoG）即時偵測與提示代理人。

## 快速開始

```bash
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.build_features   # 下載 Daphnet → data/processed/features.csv
.venv\Scripts\python -m experiments.run_all  # 全部實驗 → results/、models/fog_detector.joblib
.venv\Scripts\python -m src.stream.demo --subject S01 --speed 10   # 虛擬鞋墊即時 Demo → data/events.db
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
