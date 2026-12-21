# 論文（LaTeX，IEEE Transactions 期刊格式）

`paper/` 是一個可以直接上傳到 Overleaf 的完整專案：IEEEtran（journal）＋ XeLaTeX ＋ xeCJK，繁體中文為主；參考文獻用 biblatex（`style=ieee`，印出 DOI）＋ biber。

正文依 A2Z 寫作法組織，但不顯示 A2Z 標籤（`\az{字母}{名稱}` 只放 `\label`）；對照表、逐篇文獻整理表與領域深度研究（Deep Research）都在附錄（單欄）。

## 英文會議版（IEEE conference，目標 6 頁內）

`conference.tex` 是投稿 IEEE 研討會（ICCE-TW 2027／ICEIB 2027）用的英文版，IEEEtran `conference` 格式，章節在 `conference/`。它和中文期刊版共用 `references.bib`、`generated/results.tex` 與 `figures/*.png`，所以實驗數字同樣由 `\res{key}` 產生，`tests/test_paper_tex.py` 也會檢查它。

- 目前編譯結果：**5 頁**（Times 字型 TeX Gyre Termes），0 錯誤、0 超出版面。
- 本機（MiKTeX）：`xelatex conference.tex` → `biber conference` → `xelatex conference.tex` 兩次，輸出 `conference.pdf`（PDF 與暫存檔不進 git）。
- Overleaf：上傳方式同下，**Main document 改選 `conference.tex`**。
- 作者：Ta-Wei Lee（李達威）、Ai-Chen Lin（林愛真），Department of Artificial Intelligence and Data Science, National Chung Hsing University；不列 email。投稿前依研討會的 call for papers 確認頁數上限。
- 引用的 24 篇文獻都已在官方頁面查證並截圖，紀錄在 [`docs/reference-check/`](../docs/reference-check/README.md)。
- 和中文版的差異：Deep Research、逐篇文獻整理表、流程圖、照護者代理人與 LOSO 的虛擬碼只在中文版；英文版保留架構圖、演算法 1、主結果表、平滑參數表與門檻參數圖。

## 檔案

| 檔案 | 內容 |
|---|---|
| `main.tex` | 主檔：IEEEtran journal、字型、套件、作者、各章 `\input` |
| `sections/00-abstract.tex` … `06-conclusion.tex` | 摘要（A–F）、緒論（G–L）、相關研究（M–O）、所提方法（PA–PM）、實驗（Q–V）、討論與限制（Z）、結論（W–Y） |
| `sections/07-appendix.tex`、`03-deep-research.tex` | 附錄：文獻整理表（8 欄）、領域深度研究、A2Z 對照表、重現方式 |
| `figures/architecture.tex`、`figures/flowchart.tex` | 架構圖與流程圖（TikZ，直接編譯，不需要圖檔） |
| `figures/*.png` | 實驗結果圖，**由程式從 `results/` 複製**，請勿手改 |
| `generated/results.tex` | 所有實驗數字（`\res{key}`）與結果表格，**由程式從 `results/` 產生**，請勿手改 |
| `references.bib` | 參考文獻，書目資料取自 Crossref／DataCite（每筆都有 DOI） |
| `latexmkrc` | 讓 Overleaf／latexmk 自動使用 XeLaTeX |

## 上傳到 Overleaf 並編譯

1. 進入 `paper/` 資料夾，全選裡面的檔案與資料夾後壓縮成 zip（zip 的最上層直接就是 `main.tex`、`latexmkrc`、`sections/`、`figures/`、`generated/`、`references.bib`）。
2. Overleaf → **New Project → Upload Project** → 選 zip。
3. 編譯器：專案內的 `latexmkrc` 會自動改用 XeLaTeX。保險起見也可以手動設定：左上 **Menu → Settings → Compiler → XeLaTeX**，**Main document** 選 `main.tex`。
4. 按 **Recompile**。參考文獻（biber）與交互參照由 Overleaf 自動多次編譯處理；若參考文獻顯示為 `[?]`，再按一次 Recompile。

字型：英文為 TeX Gyre Termes（Times 系）。中文在 Overleaf 用內建的 Noto Serif／Sans CJK TC；在本機 Windows 改用新細明體（內文）與微軟正黑體（無襯線）。

本機編譯（MiKTeX，缺少的套件會自動安裝；需要 `tex-gyre` 字型套件）：

```bash
cd paper
xelatex main.tex
biber main
xelatex main.tex
xelatex main.tex
```

有 Perl 時也可以直接 `latexmk main.tex`（`latexmkrc` 已指定 XeLaTeX）。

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

作者：李達威（學號 5115050026）、林愛真（學號 5115050011），國立中興大學人工智慧與資料科學碩士在職學位學程；寫在 `main.tex` 的 `\thanks{}`。
