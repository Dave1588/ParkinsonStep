# ParkinsonStep

**巴金森氏症步態凍結（FoG）即時偵測與提示代理人**

巴金森氏症患者走路時可能突然「腳黏在地上」，這叫步態凍結（Freezing of Gait, FoG），很容易向前撲倒受傷。節律提示能幫患者恢復步伐，但一直開著的節拍器會讓人習慣也令人厭煩。ParkinsonStep 是一雙「虛擬智慧鞋墊」加上一位照護者 AI Agent：

- **患者端**：鞋墊的腳踝加速度以 64 Hz 經 MQTT 串流進系統，Random Forest 判斷是否凍結，**只在凍結開始的那一刻**發出震動或語音提示；從收到資料到發出提示的系統處理延遲 < 1 秒（實測最大 37 ms），演算法從凍結開始到判斷出來的偵測延遲中位數則是 1.31 秒（見下表）。這條即時迴路不使用 LLM。
- **照護者／物理治療師端**：用中文提問（「這週凍結幾次？多在什麼情境？」），Agent 自己選工具查事件、做統計與異常偵測、檢索有出處的知識卡，回答附出處，醫療問題附免責聲明；也能產生每週週報 PDF。
- **Dashboard**（Streamlit，繁體中文）：即時波形與偵測狀態、事件歷史、照護者對話、週報、實驗結果。

不需要任何硬體或 API key：鞋墊以公開資料集 Daphnet 重播模擬；照護者 Agent 預設離線模式（關鍵字規則選工具），在 `.env` 設定 Gemini key 後自動改用 Gemini function calling。

系統架構、元件、資料、演算法、程式對應與實驗結果見 **[DESIGN.md](DESIGN.md)**。

**專題影片**（簡報與 Demo，11 分 55 秒）：<https://youtu.be/WB8sKi23O-A>

**線上 Demo**：<https://parkinsonstep-at5qwhgvcqkvgdq3mrlesg.streamlit.app/>（Streamlit Community Cloud）。第一次開啟時會自動下載 Daphnet 並訓練偵測模型，約需 5 分鐘（本機實測 278 秒）；之後就直接進入 Dashboard。

> 本系統為課程專題的研究原型，僅供參考，不能取代醫師或物理治療師的專業判斷。照護紀錄為模擬資料。

## 主要結果

Leave-One-Subject-Out（10 位受試者）評估，完整系統（Random Forest＋2 秒因果平滑）與三個 baseline 比較：

| 方法 | F1 | Specificity | 事件偵測率 | 偵測延遲中位數 | 誤報／小時 |
|---|---|---|---|---|---|
| Freeze Index 門檻法 | 0.424 | 0.892 | 0.928 | 0.45 s | 192.1 |
| Logistic Regression | 0.425 | 0.806 | 0.981 | 0.34 s | 243.0 |
| Random Forest | 0.455 | 0.950 | 0.904 | 0.70 s | 88.5 |
| **RF＋平滑（本系統）** | **0.476** | **0.961** | 0.764 | 1.31 s | **30.1** |

數字來自 `results/summary.md`（由 `python -m experiments.run_all` 產生，重跑結果相同）。解讀與限制見 DESIGN.md §11–§12。

## Installation

**需求**：Windows 10／11、Python 3.12、可連網（第一次要安裝套件，並從 UCI 下載資料集，解壓後約 90 MB）。不需要 GPU、硬體或 API key。

```bash
git clone https://github.com/Dave1588/ParkinsonStep.git
cd ParkinsonStep
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

- 沒有 Python 3.12：`winget install Python.Python.3.12`。
- 要完全重現驗證過的環境，改裝 `requirements-lock.txt`（所有套件含相依的確切版本）。
- macOS／Linux：用 `python3.12 -m venv .venv`，並把下文的 `.venv\Scripts\` 換成 `.venv/bin/`（作者只在 Windows 上驗證過）。

**選用：Gemini**。複製 `.env.example` 為 `.env`，填入 `GEMINI_API_KEY`（模型名稱 `GEMINI_MODEL` 可留空＝`gemini-2.5-flash`）。`.env` 已列入 `.gitignore`。沒有 key 時一切照常運作（離線模式）。

## How to Run

依序執行。前兩步只需要做一次（2026-12-14 在乾淨的 venv 從零驗證：安裝套件約 1 分鐘、第 1 步約 15 秒、第 2 步約 3 分鐘）。

```bash
# 1. 下載 Daphnet（驗證 SHA-256）並計算視窗特徵 → data/raw/、data/processed/features.csv
.venv\Scripts\python -m src.build_features

# 2. 跑全部實驗（3 個 baseline 與完整系統、參數分析、最終模型）→ results/、models/fog_detector.joblib
.venv\Scripts\python -m experiments.run_all

# 3. 開 Dashboard（瀏覽器自動開 http://localhost:8501）
.venv\Scripts\streamlit run app/main.py
```

也可以不開 Dashboard，用指令列跑各部分：

```bash
.venv\Scripts\python -m src.stream.demo --subject S01 --speed 10   # 虛擬鞋墊即時 Demo → data/events.db
.venv\Scripts\python -m src.agent "這週凍結了幾次？跟上週比呢？"      # 問照護者 Agent 一個問題
.venv\Scripts\python -m src.agent --demo                           # 5 個示範問題
.venv\Scripts\python -m src.agent --report                         # 本週週報 → reports/weekly_report_<日期>.md／.pdf
.venv\Scripts\python -m src.knowledge "鞋墊的震動提示有用嗎？"        # 知識卡檢索前 3 名與出處
.venv\Scripts\python -m src.agent.simulate                         # 重新產生 4 週模擬照護紀錄（--end YYYY-MM-DD、--seed）
.venv\Scripts\python -m slides.build_deck                          # 課堂簡報 A/B/C 三種樣式 → slides/ParkinsonStep{,-B,-C}.pptx（數字與圖取自 results/；只做一版：加參數 a、b 或 c；繳交版為 C）
```

**測試**：

```bash
.venv\Scripts\python -m pytest
```

測試不需要下載資料集（用合成資料與替代模型）。

### 虛擬鞋墊 Demo 參數 `python -m src.stream.demo`

| 參數 | 預設 | 說明 |
|---|---|---|
| `--subject` | `S01` | 受試者 S01–S10 |
| `--speed` | `1` | 播放倍速；1 = 真實時間。超過 20 倍速時量到的延遲反映的是倍速（程式會提示） |
| `--minutes` | `3` | 播放幾分鐘的資料；`0` = 全部 |
| `--start` | 第一次凍結前 30 秒 | 起點（秒） |
| `--cue` | `vibration` | `vibration` 或 `voice` |
| `--queue` | — | 不用 MQTT，直接用 in-process queue |
| `--host`, `--port` | `127.0.0.1`, `1883` | MQTT broker 位址 |
| `--external-broker` | — | 連到已在 `--host:--port` 執行的 broker，不啟動內嵌 broker |
| `--db` | `data/events.db` | 事件資料庫 |

結束時印出提示次數與端到端延遲 p50／p95／max，並與 1 秒要求比較。

### 產生的檔案

| 路徑 | 由誰產生 | 進 git |
|---|---|---|
| `data/raw/`、`data/processed/features.csv` | `src.build_features` | 否 |
| `results/`（`summary.md`、CSV、PNG、`run_config.json`） | `experiments.run_all` | 是 |
| `models/fog_detector.joblib` | `experiments.run_all` | 否 |
| `data/events.db` | 即時 Demo（`sessions`／`windows`／`cues`）、`src.agent.simulate`（`fog_log`，第一次使用 Agent 時自動產生） | 否 |
| `reports/` | 週報與 Agent 的圖 | 否 |
| `slides/*.pptx` | `slides.build_deck` | 否（繳交版另外提交） |

## Demo

現場展示用的劇本（約 5 分鐘；11–12 分鐘的完整影片腳本見 [video/video_script.md](video/video_script.md)），先完成 How to Run 的 1、2 步，再 `streamlit run app/main.py`：

1. **即時監測**：S01、5 倍速、3 分鐘、震動、MQTT → 開始。約 36 秒播完（雲端 Demo 用 5 倍速；本機可用 10 倍速，約 18 秒）：波形在凍結時（灰底）變成高頻抖動、機率越過門檻、狀態轉為「偵測到步態凍結」，右側出現提示紀錄（2026-12-14 實跑 3 次）；結束時顯示延遲遠低於 1 秒。
2. **事件歷史 → 即時 Demo 紀錄**：選剛才的 session，看每次提示是正確或誤報。
3. **事件歷史 → 照護紀錄**：本週次數、每日次數圖中的異常日、時段與情境分布。
4. **照護者對話**：依序按 5 個示範問題（次數與上週比較 → 時段情境與異常日 → 轉身時的紀錄 → 震動提示有沒有用 → 週報），展開「工具」看 Agent 選了哪些工具；有 Gemini key 時同一頁改用 Gemini。
5. **週報**：產生本週週報並下載 PDF。
6. **實驗結果**：3 個 baseline 與完整系統的比較、平滑的效果、參數分析。

| 頁面 | 內容 |
|---|---|
| 即時監測 | 選受試者、倍速、播放分鐘、提示方式、傳輸方式；最近 10 秒腳踝三軸波形、平滑後凍結機率與門檻、目前狀態、提示紀錄、延遲；可中途停止 |
| 事件歷史 | 即時 Demo 各 session 的提示數、正確提示、誤報、延遲與機率曲線；模擬 4 週照護紀錄的每日次數、時段與情境分布 |
| 照護者對話 | 5 個示範問題＋自由輸入；回答附出處，醫療問題附免責聲明；可展開看工具呼叫與參數 |
| 週報 | 本週週報全文與圖，下載 PDF／Markdown |
| 實驗結果 | Baseline 指標、各受試者表、Confusion Matrix、Feature Importance、參數分析圖 |

缺少資料集或模型時，頁面會提示該跑哪個指令。

### 部署到 Streamlit Community Cloud

1. 到 <https://share.streamlit.io> 用 GitHub 帳號登入，按 **Create app → Deploy a public app from GitHub**。
2. Repository 選 `Dave1588/ParkinsonStep`，Branch `main`，Main file path `app/main.py`。
3. **Advanced settings → Python version 選 3.12**（套件版本依 3.12 鎖定）。需要 Gemini 模式時，在 Secrets 填 `GEMINI_API_KEY = "..."`；不填就是離線模式。
4. 按 Deploy。第一次啟動由 `src/dashboard/bootstrap.py` 下載 Daphnet（SHA-256 驗證）並訓練最終模型；MQTT broker 無法啟動時會自動退回 in-process queue。`packages.txt` 讓 Streamlit Cloud 安裝中文字型（週報圖表與 PDF 需要）。
5. 雲端主機 CPU 較慢：10 倍速時實測延遲 p95 約 16 秒（視窗排隊），5 倍速約 0.8 秒、2 倍速約 0.2 秒，所以 Dashboard 預設 5 倍速。

## 專案結構

```
app/                Streamlit Dashboard（main.py、views/ 各頁、charts.py）
src/
  daphnet.py        資料集下載（SHA-256 驗證）與讀取
  features.py       視窗特徵（Freeze Index、頻帶功率、統計量）
  build_features.py 產生特徵表
  detection.py      偵測器（Freeze Index 門檻法、LR、RF）與因果平滑
  evaluation.py     LOSO、視窗與事件層級指標
  knowledge.py      知識卡 TF-IDF 檢索
  stream/           虛擬鞋墊、MQTT、即時偵測、提示、事件資料庫、Demo
  agent/            照護者 Agent、LLM adapter（離線／Gemini）、工具、週報、模擬照護紀錄
  dashboard/        Dashboard 用的背景串流與表格整理；bootstrap.py 在雲端第一次啟動時準備資料與模型
experiments/        run_all.py（全部實驗）、figures.py
knowledge/          14 張繁中知識卡（附查證過的出處）
results/            實驗結果表與圖（進 git）
docs/adr/           設計決定紀錄（視窗標籤、評估規則）
docs/reference-check/ 論文引用文獻的查證紀錄與截圖
tests/              pytest
paper/ slides/ video/  論文、簡報、影片腳本
```

## 資料來源與授權

- **資料集**：Daphnet Freezing of Gait，UCI Machine Learning Repository
  - 頁面：https://archive.ics.uci.edu/dataset/245/daphnet+freezing+of+gait
  - 下載：https://archive.ics.uci.edu/static/public/245/daphnet+freezing+of+gait.zip（SHA-256 `27c6173b…c39399`，下載腳本會驗證）
  - DOI：https://doi.org/10.24432/C56K78
- **授權**：Creative Commons Attribution 4.0 International（CC BY 4.0）。本專案只下載使用，不在 repo 中重新散布原始資料。
- **引用**（資料集作者要求）：M. Bächlin, M. Plotnik, D. Roggen, I. Maidan, J. M. Hausdorff, N. Giladi, G. Tröster, "Wearable Assistant for Parkinson's Disease Patients With the Freezing of Gait Symptom," *IEEE Trans. Inf. Technol. Biomed.*, 14(2), pp. 436–446, 2010.
- **知識卡**：`knowledge/` 的內容由本組撰寫，每張卡片末尾列出參考文獻（DOI 已於 2026-12-14 以 Crossref／DataCite 核對）。
- **照護紀錄**：`fog_log` 為固定 seed 產生的模擬資料，不代表任何真實患者（產生方式見 DESIGN.md §5.4）。

## 組員

| 姓名 | 學號 | 分工 |
|---|---|---|
| 李達威 | 5115050026 | 兩人共同負責：資料、ML、實驗、Agent、Dashboard、影片 |
| 林愛真 | 5115050011 | 兩人共同負責：資料、ML、實驗、Agent、Dashboard、影片 |
