# ParkinsonStep

巴金森氏症步態凍結（FoG）即時偵測與提示代理人。

## 快速開始

```bash
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.build_features   # 下載 Daphnet → data/processed/features.csv
.venv\Scripts\python -m experiments.run_all  # 全部實驗 → results/、models/fog_detector.joblib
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
