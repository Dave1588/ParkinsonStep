---
id: freeze-index-detection
title: 用加速度計偵測凍結：Freeze Index 與穿戴式偵測
tags: 偵測, 感測器, 加速度計, 鞋墊, IMU, Freeze Index, 凍結指數, 頻率, 演算法, 準確度, sensor, detection
medical: no
---
凍結時腿部常會快速顫抖，因此加速度訊號的頻率組成會改變。Moore 等人（2008）以腳踝上的感測器記錄 11 位患者，發現凍結時 3–8 Hz（freeze band）的能量升高，而這在自主站立時看不到。他們定義 **Freeze Index（FI）= 3–8 Hz 功率 ÷ 0.5–3 Hz（locomotor band）功率**，超過門檻即判為凍結：使用全體共同門檻時可偵測 78% 的凍結事件、20% 的站立被誤判；個人化校正門檻後可提升到 89% 偵測、10% 誤判。

Bächlin 等人（2010）把這個想法做成穿戴式系統，在 10 位患者身上即時偵測凍結，sensitivity 73.1%、specificity 81.6%。ParkinsonStep 使用的 Daphnet 資料集就來自這項研究。

本系統在 FI 之外加入更多特徵與 Random Forest；各方法的實測比較見 `results/summary.md`。

## 出處
- Moore, S. T., MacDougall, H. G., & Ondo, W. G. (2008). Ambulatory monitoring of freezing of gait in Parkinson's disease. *Journal of Neuroscience Methods*, 167(2), 340–348. https://doi.org/10.1016/j.jneumeth.2007.08.023
- Bächlin, M., Plotnik, M., Roggen, D., Maidan, I., Hausdorff, J. M., Giladi, N., & Tröster, G. (2010). Wearable assistant for Parkinson's disease patients with the freezing of gait symptom. *IEEE Transactions on Information Technology in Biomedicine*, 14(2), 436–446. https://doi.org/10.1109/TITB.2009.2036165
