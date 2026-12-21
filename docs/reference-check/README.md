# 參考文獻查證紀錄（會議版論文）

查證日期：2026-12-21。範圍：`paper/conference.tex` 引用的 24 筆文獻（`paper/references.bib` 的子集）。

## 查證方式

每筆都做三件事：

1. **DOI 存在**：用 doi.org Handle API 確認 DOI 可解析，用 Crossref API 取回標題、期刊、年份，與 `references.bib` 比對。24 筆全部可解析，標題一致。
2. **官方頁面截圖**：在瀏覽器（Claude in Chrome，使用者本人的 Chrome）實際開啟頁面並截圖，檔名就是引用 key（例如 `merrill2026phia.jpg`）。
   - 22 筆是期刊論文：開 **PubMed**（美國國家醫學圖書館）的條目頁，畫面上有標題、作者、期刊、PMID 與 DOI。出版社網站（Elsevier、IEEE、MDPI、Wiley）對自動化瀏覽會跳出 CAPTCHA 或封鎖，所以統一改用 PubMed。
   - `daphnet2010dataset`：UCI Machine Learning Repository 資料集頁面（顯示 DOI 10.24432/C56K78）。
   - `liu2008isolation`：IEEE Xplore 原始頁面（顯示 DOI 10.1109/ICDM.2008.17）。
3. **引用內容**：用 NCBI E-utilities 取回 PubMed 摘要，逐一核對論文中引用的數字與敘述（下表「核對的內容」欄）。

## 結果

| 引用 key | 確認位置 | 截圖 | 論文中引用的內容（已對照原文） |
|---|---|---|---|
| moore2008ambulatory | PubMed 17928063 | [jpg](moore2008ambulatory.jpg) | Freeze Index = 3–8 Hz「freeze」頻帶功率 ÷ 0.5–3 Hz「locomotor」頻帶功率，以門檻偵測 |
| bachlin2010wearable | PubMed 19906597 | [jpg](bachlin2010wearable.jpg) | 10 位患者、實驗室行走任務、偵測凍結後給予節律聽覺提示 |
| daphnet2010dataset | UCI 資料集 245 | [jpg](daphnet2010dataset.jpg) | 資料集名稱、作者、DOI、CC BY 4.0 |
| liu2008isolation | IEEE Xplore 4781136 | [jpg](liu2008isolation.jpg) | Isolation Forest 方法（ICDM 2008） |
| nutt2011fog | PubMed 21777828 | [jpg](nutt2011fog.jpg) | 凍結為短暫、陣發性無法有效踏步，常見於起步與轉身 |
| schaafsma2003subtypes | PubMed 12823491 | [jpg](schaafsma2003subtypes.jpg) | 凍結有不同亞型（小碎步前進、原地顫抖、完全不動） |
| spildooren2010dual | PubMed 20632376 | [jpg](spildooren2010dual.jpg) | 轉身與雙重任務是凍結的主要誘因 |
| nonnekes2015management | PubMed 26018593 | [jpg](nonnekes2015management.jpg) | 凍結是跌倒的主要危險因子；臨床管理方法 |
| nieuwboer2007rescue | PubMed 17229744 | [jpg](nieuwboer2007rescue.jpg) | 居家節律提示訓練（RESCUE 試驗）。註：DOI `10.1136/jnnp.200X.097923` 中的「200X」是 BMJ 的正式 DOI，PubMed 與 doi.org 都確認可用，**不是錯字** |
| ginis2018cueing | PubMed 28890341 | [jpg](ginis2018cueing.jpg) | 提示的回顧；長期效果與轉移受限，穿戴科技可依個人調整提示 |
| allen2013falls | PubMed 23533953 | [jpg](allen2013falls.jpg) | 凍結是反覆跌倒的相關因子 |
| salomon2024contest | PubMed 38844449 | [jpg](salomon2024contest.jpg) | 1,379 隊、83 國、24,862 份方案 |
| salomon2026leaderboard | PubMed 41657009 | [jpg](salomon2026leaderboard.jpg) | 競賽優勝模型換到新的居家資料時，部分模型表現明顯下降 |
| gregorcic2025review | PubMed 40871963 | [jpg](gregorcic2025review.jpg) | 系統性回顧納入 43 篇；超過 90% 使用加速度計；僅 9 篇在真實生活情境 |
| lin2026crossdataset | PubMed 41755290 | [jpg](lin2026crossdataset.jpg) | TCN 實驗室（DAPHNET）F1 0.9999，日常生活 F1 0.55，落差 83% |
| yang2026multicentre | PubMed 42230618 | [jpg](yang2026multicentre.jpg) | 本地 ICC 0.886、外部 0.562；以 50 分鐘外部資料微調後 0.732 |
| lopes2025parcur | PubMed 41305286 | [jpg](lopes2025parcur.jpg) | 踝戴裝置、DAPHNet 訓練、14 個頻域特徵、發作後 0.7 s 內刺激、94.9% sensitivity／91.3% specificity |
| vanderlaan2026cue2walk | PubMed 42423496 | [jpg](vanderlaan2026cue2walk.jpg) | 24 位居家患者；標準設定 sensitivity 28.2%，個人化後 89.1%，延遲 1.6 s |
| merrill2026phia | PubMed 41526380 | [jpg](merrill2026phia.jpg) | PHIA 在客觀數值問題達 84% 準確率 |
| lange2026jaimes | PubMed 42761851 | [jpg](lange2026jaimes.jpg) | 88.6% 對話被評為良好；抽查 100 筆「良好」中有 4 筆（4%）含被漏掉的關鍵臨床錯誤 |
| su2025projections | PubMed 40044233 | [jpg](su2025projections.jpg) | 2050 年 2,520 萬人，較 2021 年增加 112% |
| gilat2026definition | PubMed 41513745 | [jpg](gilat2026definition.jpg) | ICFOG 提出臨床定義與供影片評分的技術定義 |
| hausdorff2026upstream | PubMed 42983899 | [jpg](hausdorff2026upstream.jpg) | 凍結前期（pre-FOG）等多階段框架 |
| sun2026cueing | PubMed 42212000 | [jpg](sun2026cueing.jpg) | 9 篇 RCT；提示訓練對凍結嚴重度無顯著改善（SMD −0.30，95% CI −0.68 至 0.09） |

結論：24 筆全部確認存在，論文中引用的數字都與原文摘要一致，沒有需要修正的書目資料。
