---
id: on-demand-cueing
title: 為什麼只在凍結時才提示（on-demand cueing）
tags: 即時提示, 按需提示, 只在凍結時, 持續提示, 習慣化, 個人化, 穿戴式, on-demand, closed-loop, context-aware
medical: no
---
傳統的節拍器提示通常持續開著。ParkinsonStep 採用「**偵測到凍結才提示**」（on-demand）的設計，依據如下：

- Bächlin 等人（2010）的穿戴式助理在偵測到凍結時才播放節律聲音；10 位測試者中，**多數表示這種依情境自動觸發的提示對他們有幫助**。
- Ginis 等人（2018）回顧 24 篇研究指出，加入提示的訓練能在訓練後立即減輕凍結，但有凍結的患者較難長期鞏固與轉移效果；穿戴式科技讓提示的**類型、內容與劑量**可以依個人需要調整。
- RESCUE 試驗（Nieuwboer et al., 2007）也觀察到停止訓練後效果減弱。

設計取捨：按需提示仰賴偵測器；漏偵時不會提示，誤報時會出現不必要的提示（本系統的實測數字見 `results/summary.md`）。

## 出處
- Bächlin, M., Plotnik, M., Roggen, D., Maidan, I., Hausdorff, J. M., Giladi, N., & Tröster, G. (2010). Wearable assistant for Parkinson's disease patients with the freezing of gait symptom. *IEEE Transactions on Information Technology in Biomedicine*, 14(2), 436–446. https://doi.org/10.1109/TITB.2009.2036165
- Ginis, P., Nackaerts, E., Nieuwboer, A., & Heremans, E. (2018). Cueing for people with Parkinson's disease with freezing of gait: a narrative review of the state-of-the-art and novel perspectives. *Annals of Physical and Rehabilitation Medicine*, 61(6), 407–413. https://doi.org/10.1016/j.rehab.2017.08.002
- Nieuwboer, A., Kwakkel, G., Rochester, L., Jones, D., van Wegen, E., Willems, A. M., Chavret, F., Hetherington, V., Baker, K., & Lim, I. (2007). Cueing training in the home improves gait-related mobility in Parkinson's disease: the RESCUE trial. *Journal of Neurology, Neurosurgery & Psychiatry*, 78(2), 134–140. https://doi.org/10.1136/jnnp.200X.097923
