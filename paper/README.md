# 論文（LaTeX，A2Z 結構）

`paper/` 是一個可以直接上傳到 Overleaf 的完整專案：XeLaTeX ＋ xeCJK，繁體中文為主。

## 檔案

| 檔案 | 內容 |
|---|---|
| `main.tex` | 主檔：版面、字型、套件、各章 `\input` |
| `sections/00-abstract.tex` … `07-appendix.tex` | 摘要（A–F）、緒論（G–L）、相關研究（M–O＋文獻整理表）、Deep Research、所提方法（PA–PM）、實驗（Q–V）、結論（W–Z）、附錄（A2Z 對照表、重現方式） |
| `figures/architecture.tex`、`figures/flowchart.tex` | 架構圖與流程圖（TikZ，直接編譯，不需要圖檔） |
| `figures/*.png` | 實驗結果圖，**由程式從 `results/` 複製**，請勿手改 |
| `generated/results.tex` | 所有實驗數字（`\res{key}`）與結果表格，**由程式從 `results/` 產生**，請勿手改 |
| `references.bib` | 參考文獻，書目資料取自 Crossref／DataCite（每筆都有 DOI） |
| `latexmkrc` | 讓 Overleaf／latexmk 自動使用 XeLaTeX |

## 上傳到 Overleaf 並編譯

1. 進入 `paper/` 資料夾，全選裡面的檔案與資料夾後壓縮成 zip（zip 的最上層直接就是 `main.tex`、`latexmkrc`、`sections/`、`figures/`、`generated/`、`references.bib`）。
2. Overleaf → **New Project → Upload Project** → 選 zip。
3. 編譯器：專案內的 `latexmkrc` 會自動改用 XeLaTeX。保險起見也可以手動設定：左上 **Menu → Settings → Compiler → XeLaTeX**，**Main document** 選 `main.tex`。
4. 按 **Recompile**。參考文獻（BibTeX）與交互參照由 Overleaf 自動多次編譯處理；若參考文獻顯示為 `[?]`，再按一次 Recompile。

字型：Overleaf 內建 Noto Serif／Sans CJK TC，`main.tex` 會自動使用；在本機 Windows 編譯時會改用微軟正黑體。

本機編譯（需安裝 TeX Live 或 MiKTeX）：

```bash
cd paper
latexmk main.tex        # latexmkrc 已指定 XeLaTeX
```

## 更新實驗數字

論文中的實驗數字一律寫成 `\res{key}`（例如 `\res{rfs/f1}`），表格寫成 `\restablebaselines` 等巨集，全部定義在 `generated/results.tex`。重跑實驗後：

```bash
.venv\Scripts\python -m experiments.run_all    # 更新 results/
.venv\Scripts\python -m experiments.paper_tex  # 更新 paper/generated/ 與 paper/figures/*.png
.venv\Scripts\python -m pytest tests/test_paper_tex.py
```

`tests/test_paper_tex.py` 檢查四件事：數字格式、`generated/results.tex` 與圖檔是否和 `results/` 同步、論文用到的每個 `\res{key}` 都有定義、正文中沒有在 `results/` 找不到的手寫小數。

可用的 key：`fi`／`lr`／`rf`／`rfs`（四組方法）、`S01`…`S10`（各受試者，RF + smoothing）、`win1`…`win4`、`sm1`…`sm12`、`thr0.1`…`thr0.9`（參數分析），後接 `/sens`、`/spec`、`/prec`、`/f1`、`/evsens`、`/latmed`、`/latmean`、`/fah`、`/events`、`/detected`、`/fa`、`/fpwin`；另有 `data/…`（資料集規模）與 `imp/<特徵>`（feature importance）。完整清單見 `generated/results.tex`。

## 組員資料

`main.tex` 的作者欄目前是佔位字 `【組員A 姓名／學號】`、`【組員B 姓名／學號】`、`【系所／學校】`，交件前請替換。
