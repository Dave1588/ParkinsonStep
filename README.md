# ParkinsonStep

巴金森氏症步態凍結（FoG）即時偵測與提示代理人。

## 快速開始

```bash
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.build_features   # 下載 Daphnet → data/processed/features.csv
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
