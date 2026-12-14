"""Build the class presentation slides/ParkinsonStep.pptx (ticket 10).

    python -m slides.build_deck          # all three styles
    python -m slides.build_deck b        # one style: a, b or c

Every experimental number comes from results/ through experiments.paper_tex.macros(), the same
source as the paper, and the result figures are the PNGs written by experiments.run_all.
The three visual styles (slides/themes.py) share every slide's content; a theme owns colour, type
and the slide frame. Style A is slides/ParkinsonStep.pptx, B and C get a -B / -C suffix. Screenshots in slides/assets/ were captured from the
Streamlit dashboard on 2026-12-14 (S01, 10x, MQTT; caregiver data are simulated).
"""

from pathlib import Path

import pandas as pd
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from experiments.paper_tex import MAIN, MAIN_THRESHOLD, macros
from slides import pptx_kit as kit
from slides.pptx_kit import (BOTTOM, CENTER, LEFT, MIDDLE, RIGHT, arrow, blank_slide, image_ratio,
                             new_presentation, notes, picture, rect, rgb, shape, style_chart_font, style_run)
from slides.themes import THEMES, Theme

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ASSETS = Path(__file__).resolve().parent / "assets"
MONO = "Consolas"

TITLE = "ParkinsonStep"
SUBTITLE = "以腳踝慣性感測器即時偵測巴金森氏症步態凍結並按需提示的 AI 代理人"
AUTHORS = "李達威、林愛真"
COURSE = "人工智慧 期末報告 · 2026"
REPO = "github.com/Dave1588/ParkinsonStep"
DATA_SOURCE = "Daphnet FoG（10 位患者，Leave-One-Subject-Out）；results/"
# Processing latency of the live stream is a single measured run, not part of results/; these are the
# paper's figures (paper/sections/05-experiments.tex, 2026-12-14, S01, 10x, MQTT). Keep them in step.
LATENCY_MS = {"p50": "8.1", "p95": "11.0", "max": "45.3"}


def output_path(theme: str) -> Path:
    suffix = "" if theme == "a" else f"-{theme.upper()}"
    return Path(__file__).resolve().parent / f"ParkinsonStep{suffix}.pptx"


def numbers() -> dict[str, str]:
    """The paper's result macros, with LaTeX thousands separators turned into commas."""
    return {k: v.replace("{,}", ",") for k, v in macros(RESULTS).items()}


class Deck:
    def __init__(self, theme: Theme):
        self.t = theme
        self.prs = new_presentation()
        self.m = numbers()

    # -- frame ---------------------------------------------------------------------------------
    def content(self, section: str, title: str, speaker_notes: str = ""):
        s = blank_slide(self.prs, self.t.background)
        self.t.draw_frame(s, section, title, len(self.prs.slides))
        if speaker_notes:
            notes(s, speaker_notes)
        return s

    # kit primitives in the theme's typeface
    def text(self, s, *args, **kw):
        kw.setdefault("face", self.t.font)
        return kit.text(s, *args, **kw)

    def labelled(self, s, *args, **kw):
        kw.setdefault("face", self.t.font)
        return kit.labelled(s, *args, **kw)

    def table(self, s, *args, **kw):
        kw.setdefault("face", self.t.font)
        kw.setdefault("header_fill", self.t.primary)
        kw.setdefault("body_color", self.t.ink)
        kw.setdefault("rule", self.t.rule)
        return kit.table(s, *args, **kw)

    def rect(self, s, x, y, w, h, **kw):
        """Plain rectangle; panels (not thin rules or bars) get rounded corners in a rounded theme."""
        if self.t.rounded and min(w, h) > 0.3:
            return shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, radius=0.08, **kw)
        return rect(s, x, y, w, h, **kw)

    def unit_axes(self, chart) -> None:
        """Value axis 0–1 in steps of 0.25, light gridlines, small slide-font tick labels."""
        axis = chart.value_axis
        axis.minimum_scale, axis.maximum_scale, axis.major_unit = 0, 1, 0.25
        axis.major_gridlines.format.line.color.rgb = rgb(self.t.grid)
        for ax in (chart.category_axis, chart.value_axis):
            ax.tick_labels.font.size = Pt(11)
            style_chart_font(ax.tick_labels.font, self.t.font, self.t.ink)

    def cite(self, s, line: str, y: float = 5.27, w: float = 8.2):
        self.t.draw_cite(s, line, y, w)

    def bullets(self, s, x, y, w, h, items, size=15, space=6):
        paras = []
        for item in items:
            paras.append(item if isinstance(item, list) else [(item, {})])
        return self.text(s, x, y, w, h, paras, size=size, color=self.t.ink, bullet="•", bullet_color=self.t.accent, space_after=space)

    def card(self, s, x, y, w, h, head, body, *, fill=None, head_color=None, size=13, head_size=14, bullet=None):
        fill, head_color = fill or self.t.pale, head_color or self.t.primary
        self.rect(s, x, y, w, h, fill=fill)
        if not self.t.rounded:
            self.rect(s, x, y, 0.05, h, fill=head_color)
        self.text(s, x + 0.15, y + 0.08, w - 0.25, 0.36, [head], face=self.t.head_font, size=head_size, bold=True, color=head_color,
             anchor=MIDDLE, margin=0)
        self.text(s, x + 0.15, y + 0.48, w - 0.25, h - 0.56, body, size=size, color=self.t.ink, margin=0,
             space_after=6 if bullet else 3, bullet=bullet, bullet_color=head_color)

    def bold(self, chunk: str, color: str | None = None):
        return (chunk, {"bold": True, "color": color or self.t.primary})

    # -- slides --------------------------------------------------------------------------------
    def cover(self):
        s = blank_slide(self.prs, self.t.dark)
        self.text(s, 0.7, 1.05, 8.6, 0.7, [TITLE], face=self.t.head_font, size=36, bold=True, color="FFFFFF")
        self.text(s, 0.7, 1.8, 8.4, 1.1, [SUBTITLE], size=22, bold=True, color="FFFFFF", line_spacing=1.1)
        self.rect(s, 0.7, 3.3, 2.0, 0.04, fill=self.t.accent)
        self.text(s, 0.7, 3.45, 8.6, 0.4, [COURSE], size=16, color=self.t.on_dark)
        self.text(s, 0.7, 3.9, 8.6, 0.4, [AUTHORS], size=15, color=self.t.on_dark_soft)
        self.text(s, 0.7, 4.85, 8.6, 0.3, [REPO], size=12, color=self.t.on_dark)
        notes(s, "開場：我們做的是鞋墊型的步態凍結偵測與提示代理人。重點有兩條迴路：患者端即時提示、照護者端對話與週報。")

    def motivation(self):
        s = self.content("動機", "2050 年全球將有 2,520 萬名巴金森氏症患者，步態凍結是反覆跌倒的重要原因",
                         "先講規模，再講凍結是什麼、為什麼危險。凍結常在轉身、通過門口、起步時發生。")
        blocks = [
            ("2,520 萬", "2050 年全球巴金森氏症患者推估，比 2021 年增加 112%", "Su et al., 2025"),
            ("腳黏在地上", "步態凍結：有意圖行走，雙腳卻短暫、陣發性地無法前進", "Giladi & Nieuwboer, 2008"),
            ("反覆跌倒", "凍結是巴金森氏症反覆跌倒的重要預測因子", "Allen et al., 2013"),
        ]
        w, gap = 2.85, 0.225
        for i, (big, body, ref) in enumerate(blocks):
            x = 0.5 + i * (w + gap)
            self.rect(s, x, 1.55, w, 2.6, fill=self.t.pale)
            self.text(s, x + 0.15, 1.7, w - 0.3, 0.8, [big], size=28, bold=True, color=self.t.primary, anchor=MIDDLE)
            self.text(s, x + 0.15, 2.55, w - 0.3, 1.1, [body], size=14, color=self.t.ink)
            self.text(s, x + 0.15, 3.75, w - 0.3, 0.3, [ref], size=10, color=self.t.muted)
        self.text(s, 0.5, 4.4, 9.0, 0.7, [[("常見誘因：", {"bold": True, "color": self.t.primary}),
                                      ("轉身、通過門口、起步、雙重任務（Spildooren et al., 2010）", {})]],
             size=15, color=self.t.ink)

    def scenario(self):
        s = self.content("動機", "患者需要凍結當下的一次提示；照護者需要看得懂的每週紀錄",
                         "情境：同一個事件，患者端要的是一次即時提示，照護者端要的是事後的紀錄與解讀。")
        self.text(s, 0.5, 1.4, 6, 0.3, ["患者（被動接收，不需操作）"], size=14, bold=True, color=self.t.accent, margin=0)
        steps = ["走向門口", "腳突然黏住\n腿部顫抖", "鞋墊震動一次\n（節律提示）", "跨出下一步"]
        w, gap = 1.95, 0.4
        for i, label in enumerate(steps):
            x = 0.5 + i * (w + gap)
            fill = self.t.hi if i == 2 else "FFFFFF"
            self.labelled(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.8, w, 0.85, label.split("\n"), fill=fill,
                     line=self.t.hi_line if i == 2 else self.t.accent, size=14, color=self.t.ink)
            if i:
                arrow(s, x - gap + 0.04, 2.225, x - 0.04, 2.225, self.t.accent)
        self.text(s, 0.5, 2.8, 9.0, 0.3, ["偵測到提示須 < 1 秒，且同一次凍結只提示一次（避免習慣化）"], size=12, color=self.t.muted, margin=0)
        self.text(s, 0.5, 3.3, 6, 0.3, ["照護者／物理治療師（對話查詢）"], size=14, bold=True, color=self.t.primary, margin=0)
        self.labelled(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.5, 3.7, 4.2, 0.95,
                 ["「這週凍結幾次？", "多在什麼情境？」"], fill="FFFFFF", line=self.t.primary, size=14, color=self.t.ink)
        arrow(s, 4.75, 4.175, 5.25, 4.175, self.t.primary)
        self.labelled(s, MSO_SHAPE.ROUNDED_RECTANGLE, 5.3, 3.7, 4.2, 0.95,
                 ["次數、與上週比較、時段與情境分布", "附知識卡出處與醫療免責"], fill=self.t.pale, line=self.t.primary, size=13, color=self.t.ink)

    def problem(self):
        s = self.content("動機", "四個挑戰各有根本原因，我們為每一個設計一個對應機制",
                         "這張是全場的設計邏輯：每個挑戰都對到一個機制，後面方法章逐一展開。")
        rows = [["挑戰", "根本原因", "本系統的機制"],
                ["即時性", "離線方法看得到未來資料；LLM 推論慢且不確定", "只用過去資料的因果視窗與平滑；LLM 不進即時迴路"],
                ["誤報", "單一視窗機率起伏大，一個尖峰就觸發", "4 視窗（2 秒）因果平均；同一段警報只提示一次"],
                ["跨患者泛化", "凍結型態因人而異，同人資料訓練又測試會高估", "Leave-One-Subject-Out；報告各受試者差異"],
                ["照護者理解", "原始訊號沒有臨床意義；LLM 可能捏造數字", "數字由工具計算；知識卡附 DOI；醫療問題附免責"]]
        self.table(s, 0.5, 1.5, 9.0, rows, [1.4, 3.6, 4.0], size=13, row_h=0.62, bold_first_col=True)
        self.cite(s, "對應論文表 III（挑戰、根本原因與對應機制）")

    def literature_ai(self):
        s = self.content("文獻", "FoG 偵測從規則走到深度學習，但換到日常資料就掉分，LLM 也還不適合放進控制迴路",
                         "由簡到繁五類。重點是最後兩欄：個人化很有效，但 LLM 會出關鍵錯誤。")
        cols = [
            ("頻譜規則", "Freeze Index＋總功率門檻", "可解釋、運算極小；門檻需個人化", "Moore 2008；Bächlin 2010"),
            ("手工特徵＋ML", "頻域特徵＋分類器", "ParCuR：踝戴 IMU，發作後 0.7 秒內觸發", "Lopes 2025"),
            ("深度學習", "國際競賽 1,379 隊", "TCN：實驗室 F1 0.9999 → 日常 0.55", "Salomon 2024；Lin 2026"),
            ("個人化提示", "Cue2walk 居家 24 人", "sensitivity 28.2% → 89.1%", "van der Laan 2026"),
            ("LLM 代理人", "PHIA：數值題 84%", "JAIMES：4% 良好對話含關鍵臨床錯誤", "Merrill 2026；Lange 2026"),
        ]
        w, gap = 1.68, 0.15
        for i, (head, idea, key, ref) in enumerate(cols):
            x = 0.5 + i * (w + gap)
            self.rect(s, x, 1.5, w, 0.45, fill=self.t.primary if i < 4 else self.t.accent)
            self.text(s, x, 1.5, w, 0.45, [head], size=13, bold=True, color="FFFFFF", align=CENTER, anchor=MIDDLE)
            self.rect(s, x, 1.95, w, 2.75, fill=self.t.pale)
            self.text(s, x + 0.1, 2.05, w - 0.2, 0.8, [idea], size=12, color=self.t.muted)
            self.text(s, x + 0.1, 2.85, w - 0.2, 1.4, [key], size=13, bold=True, color=self.t.ink)
            self.text(s, x + 0.1, 4.3, w - 0.2, 0.35, [ref], size=9, color=self.t.muted)
            if i:
                arrow(s, x - gap + 0.02, 1.725, x - 0.02, 1.725, self.t.muted, width=1)
        self.cite(s, "各研究的資料切分與指標不同，數字不能直接互相比較")

    def literature_domain(self):
        s = self.content("文獻", "提示要在凍結當下出現才有意義：持續提示會習慣化，療效證據也不一致",
                         "領域知識四點。第二點很重要：我們不宣稱能改善臨床結果。")
        cards = [
            ("凍結是陣發事件", ["轉身、門口、起步、雙重任務誘發；門診常難以誘發（Giladi 2008；Spildooren 2010）"]),
            ("提示改善步態，對凍結本身證據不一", ["重複提示訓練對凍結嚴重度：SMD −0.30（95% CI −0.68～0.09）（Sun 2026）"]),
            ("持續提示會習慣化", ["因此出現「只在凍結時提示」的按需觀點（Ginis 2018）"]),
            ("跌倒與藥效", ["凍結是反覆跌倒的危險因子；處置前先釐清藥效 on/off（Allen 2013；Nonnekes 2015）"]),
        ]
        w, h = 4.4, 1.6
        for i, (head, body) in enumerate(cards):
            x = 0.5 + (i % 2) * (w + 0.2)
            y = 1.5 + (i // 2) * (h + 0.2)
            self.card(s, x, y, w, h, head, body, size=13)

    def comparison(self):
        s = self.content("文獻", "本研究補上既有方法缺少的：即時、低誤報、可交給照護者",
                         "比較表。本研究的弱點也直接寫出來：sensitivity 偏低、只有 10 位實驗室患者。")
        rows = [["方法", "核心思想", "優點", "限制"],
                ["頻譜規則", "Freeze Index＋功率門檻", "可解釋、運算極小", "門檻需個人化"],
                ["手工特徵＋ML", "頻域／統計特徵＋分類器", "輕量、可上裝置", "多在實驗室驗證"],
                ["深度學習", "端到端學習時序特徵", "大資料下表現佳", "跨資料集落差大"],
                ["個人化提示裝置", "依患者調整偵測參數", "sensitivity 大幅提升", "需每位患者校正資料"],
                ["LLM 代理人", "LLM＋工具／檢索", "自然語言理解與解釋", "可能出現關鍵臨床錯誤"],
                ["本研究", "因果 RF＋平滑；工具化照護代理人", "即時、低誤報、可離線", "sensitivity 偏低；10 位患者"]]
        self.table(s, 0.5, 1.45, 9.0, rows, [1.6, 2.9, 2.2, 2.3], size=12, row_h=0.47, bold_first_col=True,
              row_fills={6: self.t.hi})
        self.cite(s, "對應論文表 I；引用見參考文獻頁")

    def gap(self):
        s = self.content("文獻", "研究缺口：少有研究回答「多久會提示、每小時錯幾次」，也少有人把偵測紀錄交給照護者",
                         "兩個缺口對到三個研究問題，實驗章逐一回答。")
        self.card(s, 0.5, 1.5, 4.3, 1.45, "缺口 1：評估脫離使用情境",
                  ["多數只報告視窗層級 sensitivity／specificity，少報偵測延遲與每小時誤報"], size=13)
        self.card(s, 0.5, 3.15, 4.3, 1.45, "缺口 2：照護者看不懂紀錄",
                  ["現有 LLM 系統多為一般衛教，沒有和即時偵測的事件資料結合"], size=13)
        self.rect(s, 5.1, 1.5, 4.4, 3.1, fill=self.t.hi, line=self.t.hi_line)
        self.text(s, 5.3, 1.6, 4.0, 0.4, ["研究問題"], size=15, bold=True, color=self.t.primary, margin=0)
        self.text(s, 5.3, 2.05, 4.0, 2.5, [
            [self.bold("RQ1　"), ("跨患者時，學習式偵測器是否優於 Freeze Index 門檻法？", {})],
            [self.bold("RQ2　"), ("因果平滑能否以可接受的延遲，顯著降低每小時誤報？", {})],
            [self.bold("RQ3　"), ("系統處理延遲是否 < 1 秒？", {})]], size=14, color=self.t.ink, space_after=8, margin=0)

    def architecture(self):
        s = self.content("方法", "即時迴路不經過 LLM：凍結到提示在 1 秒內完成，LLM 只服務照護者",
                         "架構圖。①–⑧ 對應作業規範的八個模組。兩條迴路共用同一個事件資料庫。")
        top_y, bottom_y, bh, bw = 1.72, 3.8, 0.8, 1.6
        xs = [0.5, 2.35, 4.2, 6.05, 7.9]
        self.text(s, 0.5, 1.38, 6, 0.3, ["即時迴路（患者端，< 1 秒，ML＋規則）"], size=13, bold=True, color=self.t.accent, margin=0)
        self.text(s, 0.5, 3.46, 6, 0.3, ["照護者迴路（LLM 理解，工具計算，數秒可接受）"], size=13, bold=True, color=self.t.primary, margin=0)
        top = ["② 虛擬鞋墊\n64 Hz IMU", "④ MQTT\n串流", "⑤ 特徵＋RF\n＋平滑", "⑦ 提示一次", "① 患者\n震動／語音"]
        for i, (x, label) in enumerate(zip(xs, top)):
            hl = i == 3
            self.labelled(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, top_y, bw, bh, label.split("\n"), fill=self.t.hi if hl else "FFFFFF",
                     line=self.t.hi_line if hl else self.t.accent, size=13, color=self.t.ink)
            if i:
                arrow(s, xs[i - 1] + bw, top_y + bh / 2, x, top_y + bh / 2, self.t.accent)
        db_y = 2.82
        self.labelled(s, MSO_SHAPE.ROUNDED_RECTANGLE, 4.2, db_y, bw, 0.5, ["④ 事件資料庫"], fill=self.t.pale, line=self.t.primary, size=12,
                 color=self.t.ink)
        arrow(s, 5.0, top_y + bh, 5.0, db_y, self.t.primary)
        bottom = ["① 照護者\n提問", "③ 照護者 Agent\nGemini／離線", "⑤ 統計＋\n異常日", "⑥ 知識卡\nTF-IDF", "⑧ 儀表板\n週報"]
        for i, (x, label) in enumerate(zip(xs, bottom)):
            self.labelled(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, bottom_y, bw, bh, label.split("\n"), fill="FFFFFF", line=self.t.primary,
                     size=13, color=self.t.ink)
            if i:
                arrow(s, xs[i - 1] + bw, bottom_y + bh / 2, x, bottom_y + bh / 2, self.t.primary)
        arrow(s, 5.0, db_y + 0.5, 5.0, bottom_y, self.t.primary)
        self.cite(s, "①–⑧：使用者、輸入、規劃代理人、資料取得、分析引擎、領域知識、決策、輸出（作業規範）", y=4.85, w=9.0)

    def detection(self):
        s = self.content("方法", "凍結時 3–8 Hz 顫抖上升：Freeze Index 抓特徵，2 秒平滑把尖峰和持續凍結分開",
                         "公式只講直覺：FI 是兩個頻帶的功率比；平滑是最近四個機率的平均；提示只在警報剛開始時發。")
        formulas = [
            ("Freeze Index（Moore 2008）", "FI = P[3, 8) Hz ÷ P[0.5, 3) Hz", "凍結頻帶 ÷ 行走頻帶；靜止時兩者都小，另加總功率特徵（Bächlin 2010）"),
            ("因果平滑", "p̄ₙ = 最近 k = 4 個視窗機率的平均", "只用過去資料；一個尖峰不會觸發"),
            ("警報與提示", "aₙ = [ p̄ₙ ≥ θ ]　　cₙ = aₙ 且非 aₙ₋₁", "提示只在警報開始時發一次，避免習慣化"),
        ]
        y = 1.45
        for head, formula, note in formulas:
            self.rect(s, 0.5, y, 5.6, 1.12, fill=self.t.pale)
            self.text(s, 0.65, y + 0.06, 5.3, 0.3, [head], size=12, bold=True, color=self.t.accent, margin=0)
            self.text(s, 0.65, y + 0.36, 5.3, 0.4, [formula], size=17, bold=True, color=self.t.primary, margin=0)
            self.text(s, 0.65, y + 0.77, 5.3, 0.3, [note], size=11, color=self.t.muted, margin=0)
            y += 1.22
        rows = [["參數", "預設值"], ["取樣率", "64 Hz（腳踝三軸）"], ["視窗／步長", "2 s／0.5 s"],
                ["特徵", "28（4 通道 × 7）"], ["模型", "Random Forest 200 棵"], ["平滑 k", "4 視窗（2 s）"],
                ["門檻 θ", f"{MAIN_THRESHOLD}（事前固定）"]]
        self.table(s, 6.4, 1.45, 3.1, rows, [1.2, 1.9], size=12, row_h=0.5)

    def flowchart(self):
        s = self.content("方法", "處理流程：即時迴路逐封包判斷，照護者迴路失敗時退回離線規則",
                         "菱形是判斷節點。左上是即時迴路的主線；下方照護者迴路的例外處理：Gemini 失敗退回離線、工具參數錯誤回傳給模型修正。")
        D, R = MSO_SHAPE.DIAMOND, MSO_SHAPE.ROUNDED_RECTANGLE
        y1, h = 1.65, 0.8
        self.text(s, 0.5, 1.33, 4, 0.3, ["即時迴路（每個封包）"], size=13, bold=True, color=self.t.accent, margin=0)
        nodes = [(R, 0.5, 1.35, ["收到 IMU 封包"]), (D, 2.05, 1.6, ["視窗就緒？"]), (R, 3.85, 1.35, ["28 特徵", "→ RF 機率 p"]),
                 (R, 5.4, 1.35, ["平滑 p̄", "（4 視窗）"]), (D, 6.95, 1.6, ["p̄ ≥ θ 且", "剛開始？"])]
        for kind, x, w, label in nodes:
            self.labelled(s, kind, x, y1, w, h, label, fill="FFFFFF", line=self.t.accent, size=11, color=self.t.ink, margin=0.02)
        for (_, xa, wa, _), (_, xb, _, _) in zip(nodes, nodes[1:]):
            arrow(s, xa + wa, y1 + h / 2, xb, y1 + h / 2, self.t.accent)
        self.labelled(s, R, 8.75, y1, 0.75, h, ["提示", "一次"], fill=self.t.hi, line=self.t.hi_line, size=11, color=self.t.ink, margin=0.02)
        arrow(s, 8.55, y1 + h / 2, 8.75, y1 + h / 2, self.t.accent)
        self.text(s, 2.05, y1 + h + 0.02, 1.6, 0.25, ["否 → 等下一包"], size=10, color=self.t.muted, align=CENTER, margin=0)
        self.text(s, 6.95, y1 + h + 0.02, 1.6, 0.25, ["否 → 不提示"], size=10, color=self.t.muted, align=CENTER, margin=0)
        self.text(s, 3.85, y1 + h + 0.02, 4.6, 0.25, ["每個判斷與延遲都寫入事件資料庫"], size=10, color=self.t.muted, margin=0)

        y2 = 3.55
        self.text(s, 0.5, 3.0, 4, 0.3, ["照護者迴路（每個問題）"], size=13, bold=True, color=self.t.primary, margin=0)
        self.labelled(s, R, 0.5, y2, 1.25, h, ["照護者", "提問"], fill="FFFFFF", line=self.t.primary, size=11, color=self.t.ink, margin=0.02)
        self.labelled(s, D, 1.95, y2, 1.55, h, ["有 Gemini", "API key？"], fill="FFFFFF", line=self.t.primary, size=11, color=self.t.ink,
                 margin=0.02)
        arrow(s, 1.75, y2 + h / 2, 1.95, y2 + h / 2, self.t.primary)
        self.labelled(s, R, 3.8, y2 - 0.25, 1.6, 0.55, ["是：Gemini 函式呼叫", "（最多 5 輪）"], fill=self.t.pale, line=self.t.primary, size=10,
                 color=self.t.ink, margin=0.02)
        self.labelled(s, R, 3.8, y2 + 0.5, 1.6, 0.55, ["否：離線關鍵字", "規則選工具"], fill=self.t.pale, line=self.t.primary, size=10, color=self.t.ink,
                 margin=0.02)
        arrow(s, 3.5, y2 + h / 2, 3.8, y2 + 0.02, self.t.primary)
        arrow(s, 3.5, y2 + h / 2, 3.8, y2 + 0.78, self.t.primary)
        self.labelled(s, R, 5.7, y2, 1.25, h, ["呼叫工具", "（統計、週報）"], fill="FFFFFF", line=self.t.primary, size=11, color=self.t.ink,
                 margin=0.02)
        arrow(s, 5.4, y2 + 0.02, 5.7, y2 + h / 2, self.t.primary)
        arrow(s, 5.4, y2 + 0.78, 5.7, y2 + h / 2, self.t.primary)
        self.labelled(s, D, 7.15, y2, 1.25, h, ["有異常日？"], fill="FFFFFF", line=self.t.primary, size=10, color=self.t.ink, margin=0.02)
        arrow(s, 6.95, y2 + h / 2, 7.15, y2 + h / 2, self.t.primary)
        self.labelled(s, R, 8.6, y2, 0.9, h, ["回答＋出處", "＋免責"], fill=self.t.hi, line=self.t.hi_line, size=10, color=self.t.ink, margin=0.02)
        arrow(s, 8.4, y2 + h / 2, 8.6, y2 + h / 2, self.t.primary)
        self.text(s, 6.6, y2 + h + 0.05, 2.9, 0.45, ["是：加查「何時回診」知識卡", "Gemini 失敗：退回離線並註明"], size=10,
             color=self.t.muted, margin=0)

    def pseudocode(self):
        s = self.content("方法", "演算法：批次實驗與即時串流共用同一份特徵與平滑，實驗數字可在串流上重現",
                         "這是即時偵測的核心迴圈，約 15 行。src/stream/live.py。")
        code = [
            "Input: 腳踝加速度串流 (64 Hz)、模型 M、N=128、H=32、k=4、θ=0.5",
            "buffer ← ∅;  smoother ← 長度 k 的佇列;  alarm_on ← false",
            "for each 樣本 s from MQTT:",
            "    if 新片段 or 時間斷點: 清空 buffer、smoother;  alarm_on ← false",
            "    buffer.append(s)            # 只保留最後 N 個",
            "    if 視窗未滿 or 未到步長 H: continue",
            "    φ  ← Features(buffer)      # 28 特徵，含 Freeze Index",
            "    p  ← M.predict_proba(φ)    # Random Forest",
            "    p_avg ← mean(最近 ≤ k 個 p)  # 因果平滑",
            "    a ← (p_avg ≥ θ);  c ← a and not alarm_on;  alarm_on ← a",
            "    if c: 發出震動／語音提示    # 警報開始時只提示一次",
            "    寫入 events.db（機率、警報、延遲）",
        ]
        self.rect(s, 0.5, 1.45, 6.3, 3.65, fill="F7F7F7", line=self.t.rule)
        self.text(s, 0.65, 1.55, 6.05, 3.5, code, face=MONO, size=11, color=self.t.ink, space_after=2, margin=0)
        self.text(s, 7.05, 1.45, 2.45, 0.35, ["為什麼可信"], size=15, bold=True, color=self.t.accent, margin=0)
        self.bullets(s, 7.05, 1.9, 2.45, 3.2, [
            "src/features.py 同時給批次實驗與串流使用",
            "單元測試保證批次平滑與逐窗平滑輸出相同",
            "照護者端演算法與 LOSO 評估見論文演算法 2、3"], size=13)

    def worked_example(self):
        s = self.content("方法", "示意：機率逐窗升高，平均到第 5 個視窗才越過 0.5，只震動一次",
                         "數值是示意，不是實驗結果。重點是平滑造成的延遲與「只提示一次」。")
        p = [0.1, 0.2, 0.4, 0.7, 0.8, 0.8, 0.75, 0.3]
        smooth = [sum(p[max(0, i - 3):i + 1]) / len(p[max(0, i - 3):i + 1]) for i in range(len(p))]
        data = CategoryChartData()
        data.categories = [f"w{i + 1}" for i in range(len(p))]
        data.add_series("RF 機率 p", p)
        data.add_series("平滑 p̄（4 視窗）", [round(v, 3) for v in smooth])
        data.add_series(f"門檻 θ = {MAIN_THRESHOLD}", [MAIN_THRESHOLD] * len(p))
        gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.5), Inches(1.4), Inches(5.9), Inches(3.75), data)
        chart = gf.chart
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(11)
        style_chart_font(chart.legend.font, self.t.font, self.t.ink)
        colors = [self.t.dimmed, self.t.primary, self.t.hi_line]
        for series, color in zip(chart.plots[0].series, colors):
            series.format.line.color.rgb = rgb(color)
            series.format.line.width = Pt(2.25)
            series.smooth = False
            series.marker.format.fill.solid()
            series.marker.format.fill.fore_color.rgb = rgb(color)
            series.marker.format.line.color.rgb = rgb(color)
        chart.plots[0].series[2].marker.style = None
        self.unit_axes(chart)
        first_alarm = next(i for i, v in enumerate(smooth) if v >= MAIN_THRESHOLD)
        self.text(s, 6.7, 1.45, 2.8, 0.35, ["發生了什麼"], size=15, bold=True, color=self.t.accent, margin=0)
        self.bullets(s, 6.7, 1.9, 2.8, 3.2, [
            f"w4 機率已達 0.7，但平均 {smooth[3]:.2f} 仍低於門檻",
            [self.bold(f"w{first_alarm + 1} 平均 {smooth[first_alarm]:.2f} ≥ 0.5"), ("：警報開始，震動一次", {})],
            "之後警報持續但不再重複震動；機率下降後警報結束"], size=13)
        self.cite(s, "示意數值（非實驗結果），對應論文「所提方法：運作範例」")

    def mindsets(self):
        s = self.content("方法", "Deep Research：五個領域思維，直接決定了評估單位、提示方式與照護者功能",
                         "Deep Research 的五個核心思維。每一個都落到一個設計決策。")
        rows = [["核心思維", "對設計的影響"],
                ["凍結是陣發、受情境觸發的事件", "以「事件」評估（偵測率、延遲、誤報）；記錄情境分布"],
                ["藥效狀態（on/off）是理解凍結的前提", "週報呈現時段分布；建議回診但不給用藥建議"],
                ["外部提示有效，但應按需使用", "只在警報開始時提示一次；震動或語音可選"],
                ["臨床終點是跌倒，安全優先", "同時報告延遲與誤報；系統定位為輔助"],
                ["凍結有頻譜特徵，但要和靜止分開", "Freeze Index＋總功率特徵；FI 門檻法當 baseline"]]
        self.table(s, 0.5, 1.5, 9.0, rows, [3.9, 5.1], size=13, row_h=0.58, bold_first_col=True)
        self.cite(s, "完整論證與文獻見論文「領域深度研究」章（含 10 個深度理解問題）")

    def controversies(self):
        s = self.content("方法", "三個專業爭論中，我們選擇：凍結後偵測、輕量可解釋模型、按需提示",
                         "三個爭論都沒有定論，我們把選擇與理由講清楚。")
        items = [
            ("偵測 vs 預測", "預測可在凍結前預警，但凍結前期缺乏一致定義（Hausdorff 2026）",
             "選偵測，並以延遲衡量及時性"),
            ("深度學習 vs 手工特徵", "深度模型在大資料占優，但跨資料集掉分（F1 0.9999 → 0.55）",
             "選 28 特徵＋RF：可解釋、適合鞋墊"),
            ("持續 vs 按需提示", "持續提示證據多但會習慣化；按需效果取決於偵測器",
             "選按需，並量化偵測錯誤的影響"),
        ]
        w, gap = 2.9, 0.15
        for i, (head, debate, choice) in enumerate(items):
            x = 0.5 + i * (w + gap)
            self.rect(s, x, 1.5, w, 0.5, fill=self.t.primary)
            self.text(s, x, 1.5, w, 0.5, [head], size=14, bold=True, color="FFFFFF", align=CENTER, anchor=MIDDLE)
            self.rect(s, x, 2.0, w, 1.75, fill=self.t.pale)
            self.text(s, x + 0.12, 2.1, w - 0.24, 1.6, [debate], size=13, color=self.t.ink)
            self.rect(s, x, 3.85, w, 1.05, fill=self.t.hi, line=self.t.hi_line)
            self.text(s, x + 0.12, 3.9, w - 0.24, 0.95, [[self.bold("本研究："), (choice, {})]], size=13, color=self.t.ink,
                 anchor=MIDDLE)

    def setup(self):
        m = self.m
        s = self.content("實驗", "以 Daphnet 10 位患者做 Leave-One-Subject-Out，同時報告視窗與事件層級指標",
                         "資料與驗證。LOSO 是重點：每位受試者都由沒看過他資料的模型預測。")
        stats = [(m["data/subjects"], "位患者"), (m["data/windows"], "個 2 秒視窗"),
                 (m["data/events"], "次凍結事件"), (m["data/hours"], "小時監測")]
        for i, (big, label) in enumerate(stats):
            y = 1.45 + i * 0.9
            self.text(s, 0.5, y, 1.9, 0.8, [big], size=26, bold=True, color=self.t.primary, anchor=MIDDLE, align=RIGHT)
            self.text(s, 2.5, y, 2.1, 0.8, [label], size=13, color=self.t.ink, anchor=MIDDLE)
        self.card(s, 4.9, 1.45, 4.6, 1.2, "比較方法（由經典到完整系統）",
                  ["FI 門檻法 → Logistic Regression → Random Forest → RF＋平滑（完整系統）"], size=13)
        self.card(s, 4.9, 2.8, 4.6, 1.2, "指標（看結果前定稿）",
                  ["視窗：Sens.、Spec.、F1；事件：偵測率、延遲、每小時誤報"], size=13)
        self.card(s, 4.9, 4.15, 4.6, 0.95, "驗證", ["LOSO，seed 42；FI 門檻只在訓練受試者上調"], size=13)
        self.cite(s, f"凍結視窗 {m['data/fogwindows']} 個（{m['data/fogpct']}%）；只用腳踝三軸，丟棄非實驗標註")

    def main_result(self):
        m = self.m
        s = self.content("實驗", f"RF＋平滑把誤報降到每小時 {m['rfs/fah']} 次（門檻法 {m['fi/fah']}），代價是事件偵測率降為 {m['rfs/evsens']}",
                         "主結果。F1、specificity、precision 都最高；誤報最低。代價是事件偵測率與延遲。")
        fig = RESULTS / "baselines.png"
        fh = 9.0 * image_ratio(fig)
        picture(s, fig, 0.5, 1.35, w=9.0)
        # yellow box on the RF + smoothing bar of the false-alarm panel (last panel, last bar)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 9.05, 1.35 + fh * 0.62, 0.42, 0.5, line=self.t.hi_line, line_w=2.25, radius=0.15)
        self.bullets(s, 0.5, 1.35 + fh + 0.1, 9.0, 1.0, [
            [self.bold(f"誤報 {m['rfs/fah']} 次／小時"), (f"四組最低（LR {m['lr/fah']}）；特異度 {m['rfs/spec']}、F1 {m['rfs/f1']} 也最高", {})],
            [self.bold("代價："), (f"事件偵測率 {m['rf/evsens']} → {m['rfs/evsens']}、延遲中位數 {m['rf/latmed']} → {m['rfs/latmed']} 秒", {})],
        ], size=14, space=4)
        self.cite(s, f"資料：{DATA_SOURCE}baselines.csv")

    def why_events(self):
        m = self.m
        base = pd.read_csv(RESULTS / "baselines.csv").set_index("method")
        rf, rfs = base.loc["Random Forest"], base.loc[MAIN]
        fp_drop = 1 - rfs["fp"] / rf["fp"]
        fa_drop = 1 - rfs["false_alarms"] / rf["false_alarms"]
        s = self.content("實驗", f"平滑只少了 {fp_drop:.0%} 的偽陽性視窗，卻消掉 {fa_drop:.0%} 的誤報次數",
                         "為什麼視窗指標和使用者感受不同：平滑消掉的是零散短警報，也就是最惱人的錯誤震動。")
        fig = RESULTS / "confusion_matrices.png"
        fh = 9.0 * image_ratio(fig)
        picture(s, fig, 0.5, 1.35, w=9.0)
        self.bullets(s, 0.5, 1.35 + fh + 0.1, 9.0, 1.3, [
            [self.bold("偽陽性視窗 "), (f"{m['rf/fpwin']} → {m['rfs/fpwin']}，但誤報次數 {m['rf/fa']} → {m['rfs/fa']}", {})],
            [self.bold("事件層級才是使用者感受："), (f"視窗 sensitivity {m['rfs/sens']}，但 {m['rfs/evsens']} 的凍結至少被提示一次", {})],
        ], size=14, space=4)
        self.cite(s, f"資料：{DATA_SOURCE}baselines.csv、confusion_matrices.png")

    def per_subject(self):
        m = self.m
        subj = pd.read_csv(RESULTS / "per_subject.csv")
        subj = subj[(subj["method"] == MAIN) & (subj["events"] > 0)]
        lo, hi = subj.loc[subj["sensitivity"].idxmin()], subj.loc[subj["sensitivity"].idxmax()]
        s = self.content("實驗", f"受試者間差異遠大於方法間差異：sensitivity 從 {lo['sensitivity']:.3f}（{lo['subject']}）到 {hi['sensitivity']:.3f}（{hi['subject']}）",
                         "合併數字背後最重要的限制：對沒看過的患者泛化有限。")
        data = CategoryChartData()
        data.categories = list(subj["subject"])
        data.add_series("Sensitivity", [round(v, 3) for v in subj["sensitivity"]])
        gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.5), Inches(1.4), Inches(5.9), Inches(3.75), data)
        chart = gf.chart
        chart.has_legend = False
        chart.has_title = True
        chart.chart_title.text_frame.text = "各受試者 Sensitivity（RF＋平滑）"
        style_run(chart.chart_title.text_frame.paragraphs[0].runs[0], self.t.font, 12, True, self.t.ink)
        plot = chart.plots[0]
        plot.gap_width = 60
        plot.has_data_labels = True
        labels = plot.data_labels
        labels.number_format, labels.number_format_is_linked = "0.00", False
        labels.position = XL_LABEL_POSITION.OUTSIDE_END
        labels.font.size = Pt(11)
        style_chart_font(labels.font, self.t.font, self.t.ink)
        pooled = float(m["rfs/sens"])
        for point, value in zip(plot.series[0].points, subj["sensitivity"]):
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = rgb(self.t.accent if value >= pooled else self.t.dimmed)
        self.unit_axes(chart)
        self.text(s, 6.7, 1.45, 2.8, 0.35, ["怎麼看"], size=15, bold=True, color=self.t.accent, margin=0)
        self.bullets(s, 6.7, 1.9, 2.8, 3.2, [
            f"藍色：高於合併值 {m['rfs/sens']}",
            f"每小時誤報從 S10 的 {m['S10/fah']} 到 S01 的 {m['S01/fah']} 次",
            "S04、S10 沒有凍結，只計入特異度與誤報",
            "凍結型態（顫抖、碎步、不動）因人而異"], size=13)
        self.cite(s, f"資料：{DATA_SOURCE}per_subject.csv（RF＋平滑）")

    def importance(self):
        m = self.m
        s = self.content("實驗", "模型最依賴 Freeze Index 與峰度，符合領域知識；但 mean_fwd 居首需要小心",
                         "feature importance 用來檢查模型是否合理。mean_fwd 可能只是感測器擺放角度。")
        fig = RESULTS / "feature_importance.png"
        h = 3.75
        picture(s, fig, 0.5, 1.4, h=h)
        x = 0.5 + h / image_ratio(fig) + 0.3
        self.text(s, x, 1.45, 9.5 - x, 0.35, ["解讀"], size=15, bold=True, color=self.t.accent, margin=0)
        self.bullets(s, x, 1.9, 9.5 - x, 3.2, [
            f"前十名中 Freeze Index 類占三個（垂直 {m['imp/freeze_index_vert']}、前後 {m['imp/freeze_index_fwd']}、合成 {m['imp/freeze_index_mag']}）",
            "峰度、標準差緊隨其後：符合「3–8 Hz 顫抖、步態節律消失」",
            [self.bold("注意："), (f"mean_fwd（{m['imp/mean_fwd']}）居首，可能反映擺放角度而非步態", {})]], size=13)
        self.cite(s, f"資料：{DATA_SOURCE}feature_importance.png（最終 Random Forest）")

    def tuning(self):
        m = self.m
        s = self.content("實驗", f"門檻是「漏提示 vs 錯誤震動」的旋鈕：{m['thrbest/value']} 的 F1 最高但為事後得知，主結果維持 0.5",
                         "參數分析只呈現取捨，不回頭挑最佳值。實際使用時由患者與治療師依跌倒風險決定。")
        fig = RESULTS / "sweep_threshold.png"
        fh = 9.0 * image_ratio(fig)
        picture(s, fig, 0.5, 1.35, w=9.0)
        self.bullets(s, 0.5, 1.35 + fh + 0.1, 9.0, 1.3, [
            [self.bold(f"θ = {m['thrbest/value']}："), (f"F1 {m['thrbest/f1']}、事件偵測率 {m['thrbest/evsens']}，但每小時誤報 {m['thrbest/fah']} 次", {})],
            [self.bold("θ = 0.6："), (f"每小時誤報降到 {m['thr0.6/fah']} 次，事件偵測率降為 {m['thr0.6/evsens']}", {})],
            [self.bold("平滑 k = 1 → 4："), (f"誤報 {m['sm1/fah']} → {m['sm4/fah']} 次／小時，之後報酬遞減", {})],
        ], size=13, space=3)
        self.cite(s, f"資料：{DATA_SOURCE}sweep_threshold.png、sweep_smoothing.csv")

    def demo_live(self):
        s = self.content("實驗", "Demo：凍結出現時警報並震動一次，處理延遲只有毫秒等級，遠低於 1 秒",
                         "現場或影片 Demo：S01、10 倍速、MQTT。灰底是資料集標註的真實凍結，偵測端看不到這個標註。")
        alarm, summary = ASSETS / "demo_live_alarm.png", ASSETS / "demo_live_summary.png"
        w = 6.2
        picture(s, alarm, 0.5, 1.4, w=w)
        ah = w * image_ratio(alarm)
        picture(s, summary, 0.5, 1.4 + ah + 0.08, w=w)
        self.rect(s, 0.5, 1.4, w, ah + 0.08 + w * image_ratio(summary), line=self.t.rule)
        self.text(s, 7.0, 1.45, 2.5, 0.35, ["量測（RQ3）"], size=15, bold=True, color=self.t.accent, margin=0)
        self.bullets(s, 7.0, 1.9, 2.5, 3.0, [
            [self.bold(f"p50 {LATENCY_MS['p50']} ms"), (f"、p95 {LATENCY_MS['p95']} ms、最大 {LATENCY_MS['max']} ms", {})],
            "量測到判斷完成，含 MQTT 與推論",
            "瓶頸是演算法的偵測延遲，不是運算"], size=13)
        self.cite(s, "論文實測：2026-12-14，S01 3 分鐘、10 倍速、MQTT；截圖為同日 Demo 畫面，每次執行略有差異", w=9.0)

    def demo_caregiver(self):
        s = self.content("實驗", "Demo：照護者用對話查詢，數字由工具計算，回答附出處與醫療免責",
                         "照護者端：離線模式也能完整運作；有 Gemini key 時同一頁改用 Gemini。照護紀錄是模擬資料。")
        chat, report = ASSETS / "demo_chat.png", ASSETS / "demo_report.png"
        w = 5.9
        picture(s, chat, 0.5, 1.4, w=w)
        ch = w * image_ratio(chat)
        self.rect(s, 0.5, 1.4, w, ch, line=self.t.rule)
        rh = w * image_ratio(report)
        picture(s, report, 0.5, 1.4 + ch + 0.1, w=w)
        self.rect(s, 0.5, 1.4 + ch + 0.1, w, rh, line=self.t.rule)
        self.text(s, 6.7, 1.45, 2.8, 0.35, ["照護者端"], size=15, bold=True, color=self.t.accent, margin=0)
        self.bullets(s, 6.7, 1.9, 2.8, 3.2, [
            "5 個工具：事件查詢、統計、分布、知識檢索、週報",
            "異常日（Isolation Forest）自動加查「何時回診」",
            "週報可下載 PDF",
            "LLM 只負責理解與措辭"], size=13)
        self.cite(s, "截圖：2026-12-14 Streamlit 儀表板（離線模式）；4 週照護紀錄為模擬資料，不代表真實患者", w=9.0)

    def contributions(self):
        m = self.m
        s = self.content("結論", "貢獻：學習式偵測部分勝出、平滑有效但有代價、即時性達標",
                         "回答三個研究問題，並把代價講清楚。")
        ev_drop = 100 * (float(m["rf/evsens"]) - float(m["rfs/evsens"]))
        lat_up = float(m["rfs/latmed"]) - float(m["rf/latmed"])
        rows =[["研究問題", "結論", "證據"],
                ["RQ1 學習式 vs 門檻法", "部分支持", f"RF 的 F1 {m['rf/f1']}、特異度 {m['rf/spec']} 高於門檻法（{m['fi/f1']}、{m['fi/spec']}）；LR 與門檻法相當"],
                ["RQ2 平滑降低誤報", "支持，有代價", f"誤報 {m['rf/fah']} → {m['rfs/fah']} 次／小時；事件偵測率 −{ev_drop:.0f} 個百分點、延遲 +{lat_up:.1f} 秒"],
                ["RQ3 處理延遲 < 1 秒", "支持", f"毫秒等級；偵測延遲中位數 {m['rfs/latmed']} 秒才是瓶頸"]]
        self.table(s, 0.5, 1.45, 9.0, rows, [2.2, 1.5, 5.3], size=12, row_h=0.62, bold_first_col=True)
        self.text(s, 0.5, 4.15, 9.0, 0.9, [
            [self.bold("系統面："), ("雙迴路架構、事前固定的事件層級評估、14 張附 DOI 的知識卡；無硬體、無 API key 也能跑完全部實驗與 Demo", {})]],
            size=13, color=self.t.ink)

    def limitations(self):
        m = self.m
        s = self.content("結論", "限制：誤報仍偏高、只有 10 位實驗室患者；下一步是個人化門檻與實體鞋墊",
                         "限制要誠實講：錯誤震動的頻率對日常使用還太多。")
        self.card(s, 0.5, 1.45, 4.4, 3.6, "限制", [
            f"誤報 {m['rfs/fah']} 次／小時，約每 {60 / float(m['rfs/fah']):.0f} 分鐘一次錯誤震動",
            "10 位患者、實驗室資料；受試者差異大",
            "mean_fwd 可能反映感測器擺放",
            "是偵測而非預測；無實體硬體、照護紀錄為模擬",
            "不宣稱改善臨床結果"], head_color=self.t.primary, size=14, bullet="•")
        self.card(s, 5.1, 1.45, 4.4, 3.6, "未來方向", [
            "個人化門檻與少量資料微調",
            "姿態不變特徵（重力方向校正）",
            "凍結前預測（pre-FoG）",
            "足底壓力＋ESP32 實體鞋墊，量測無線延遲",
            "真實照護者與物理治療師評估"], head_color=self.t.accent, size=14, bullet="•")

    def references(self):
        s = self.content("結論", "參考文獻（節選，完整 37 筆見論文）", "")
        refs = [
            "Allen, N. E. et al. (2013). Parkinson's Disease, 906274.",
            "Bächlin, M. et al. (2010). IEEE Trans. Inf. Technol. Biomed., 14(2).",
            "Giladi, N., & Nieuwboer, A. (2008). Movement Disorders, 23(S2).",
            "Ginis, P. et al. (2018). Ann. Phys. Rehabil. Med., 61(6).",
            "Gregorčič, M., & Georgiev, D. (2025). Sensors, 25(16).",
            "Hausdorff, J. M. et al. (2026). Eur. J. Neurosci.",
            "Lange, F. et al. (2026). Lancet Reg. Health Eur.",
            "Lin, W., & Grewal, S. S. (2026). Sensors, 26(4).",
            "Lopes, T. et al. (2025). Sensors, 25(22).",
            "Merrill, M. A. et al. (2026). Nature Communications.",
            "Moore, S. T. et al. (2008). J. Neurosci. Methods, 167(2).",
            "Roggen, D., & Plotnik, M. (2010). Daphnet FoG, UCI ML Repository.",
            "Salomon, A. et al. (2024). Nature Communications, 15.",
            "Spildooren, J. et al. (2010). Movement Disorders, 25(15).",
            "Su, D. et al. (2025). BMJ, 388.",
            "Sun, Q. et al. (2026). Front. Aging Neurosci.",
            "van der Laan, M. et al. (2026). Eur. J. Neurosci.",
            "Yang, P.-K. et al. (2026). npj Parkinson's Disease.",
        ]
        half = (len(refs) + 1) // 2
        for col, chunk in enumerate((refs[:half], refs[half:])):
            self.text(s, 0.5 + col * 4.6, 1.45, 4.4, 3.7, chunk, size=11, color=self.t.ink, space_after=4)

    def closing(self):
        m = self.m
        s = blank_slide(self.prs, self.t.dark)
        self.text(s, 0.7, 0.55, 8.6, 0.4, ["結論"], size=16, color=self.t.on_dark)
        self.rect(s, 0.7, 1.0, 2.0, 0.04, fill=self.t.accent)
        self.text(s, 0.7, 1.2, 8.6, 2.6, [
            "1　按需提示的核心問題是「誤報 vs 及時性」的取捨，不只是分類準確率",
            f"2　RF＋2 秒因果平滑：F1 {m['rfs/f1']}、每小時誤報 {m['rfs/fah']} 次，四組最佳；處理延遲毫秒等級",
            "3　LLM 留在照護者端：數字與出處由工具產生，換 LLM 也不改變證據來源"],
            size=17, color="FFFFFF", space_after=12, line_spacing=1.1)
        self.text(s, 0.7, 4.1, 4.0, 0.7, ["Q & A"], size=32, bold=True, color="FFFFFF", anchor=MIDDLE)
        self.text(s, 4.8, 4.1, 4.5, 0.7, [AUTHORS, REPO], size=13, color=self.t.on_dark_soft, align=RIGHT, anchor=MIDDLE)
        self.t.draw_page_on_dark(s, len(self.prs.slides))
        notes(s, "這張留在畫面上回答問題。")

    def build(self, out: Path) -> Path:
        for make in [self.cover, self.motivation, self.scenario, self.problem, self.literature_ai,
                     self.literature_domain, self.comparison, self.gap, self.architecture, self.detection,
                     self.flowchart, self.pseudocode, self.worked_example, self.mindsets, self.controversies,
                     self.setup, self.main_result, self.why_events, self.per_subject, self.importance,
                     self.tuning, self.demo_live, self.demo_caregiver, self.contributions, self.limitations,
                     self.references, self.closing]:
            make()
        out.parent.mkdir(parents=True, exist_ok=True)
        self.prs.save(out)
        return out


def build(theme: str = "a", out: Path | None = None) -> Path:
    return Deck(THEMES[theme]).build(out or output_path(theme))


if __name__ == "__main__":
    import sys
    for name in sys.argv[1:] or sorted(THEMES):
        print(build(name.lower()))
