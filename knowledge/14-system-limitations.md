---
id: system-limitations
title: ParkinsonStep 的系統限制
tags: 限制, 準確度, 準不準, 誤報, 漏偵, 可靠, 免責, 資料集, Daphnet, limitation, accuracy, false alarm
medical: no
---
ParkinsonStep 是課程專題的研究原型，**不是醫療器材，不能取代醫師判斷**。使用時請注意：

- **資料有限**：偵測模型只用 Daphnet 資料集訓練與評估（10 位患者、實驗室內的行走任務、腳踝加速度計；Bächlin et al., 2010）。真實居家環境、不同患者與鞋墊位置的表現未經驗證。
- **會漏偵也會誤報**：2026-12-14 以 Leave-One-Subject-Out 實測，完整系統（Random Forest＋平滑）的視窗 sensitivity 為 0.425、specificity 為 0.961；76.4% 的凍結事件至少被偵測到一次，偵測延遲中位數 1.31 秒，誤報約每小時 30 次。最新數字以 `results/summary.md` 為準。
- **沒有實體硬體**：「虛擬鞋墊」是重播資料集，提示也是模擬的。
- **只能偵測、不能預測**：系統在凍結發生後才偵測，無法事先預警。
- **週報與聊天回答僅供參考**：對話助理的回答來自本知識庫與事件統計；醫療決定請諮詢醫療團隊。

## 出處
- Bächlin, M., Plotnik, M., Roggen, D., Maidan, I., Hausdorff, J. M., Giladi, N., & Tröster, G. (2010). Wearable assistant for Parkinson's disease patients with the freezing of gait symptom. *IEEE Transactions on Information Technology in Biomedicine*, 14(2), 436–446. https://doi.org/10.1109/TITB.2009.2036165
- Roggen, D., & Plotnik, M. (2010). Daphnet Freezing of Gait [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C56K78
- ParkinsonStep 實驗結果：`results/summary.md`（由 `python -m experiments.run_all` 產生）
