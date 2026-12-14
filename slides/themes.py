"""Visual styles for the class deck. Content and numbers are shared; a theme owns colour, type and the frame.

A  communication-first academic (Anthropic pptx + Gabberflast academic-pptx): white, navy/blue,
   breadcrumb header, action titles.
B  scientific talk (K-Dense scientific-slides): teal "medicine" palette, large bold titles, coral
   highlight, footer band carrying the page number and the source line.
C  Academic Light (Noi1r powerpoint-slides): dark title bar, light grey canvas, serif headings,
   colour-blind-safe accents.
"""

from dataclasses import dataclass

from slides.pptx_kit import MIDDLE, RIGHT, rect, text

SECTIONS = ["動機", "文獻", "方法", "實驗", "結論"]
SECTION_EN = {"動機": "Motivation", "文獻": "Literature", "方法": "Method", "實驗": "Experiments", "結論": "Conclusion"}
DECK_NAME = "ParkinsonStep"
FOOTER_LABEL = "ParkinsonStep ｜ 人工智慧期末報告"


@dataclass(frozen=True)
class Theme:
    key: str
    frame: str            # "crumb" (A), "band" (B) or "bar" (C)
    primary: str          # titles, table headers, dark slides
    accent: str           # bullets, arrows, secondary headings (text-safe on the canvas)
    ink: str
    muted: str
    rule: str
    hi: str               # the one highlight fill for the key finding
    hi_line: str
    pale: str             # card fill
    crumb: str            # header / footer band fill
    grid: str
    dimmed: str           # de-emphasised bars and lines
    background: str
    dark: str             # cover and closing background
    on_dark: str          # secondary text on the dark slides
    on_dark_soft: str
    font: str = "Arial"
    head_font: str = "Arial"
    title_size: int = 22
    rounded: bool = False  # cards and panels with rounded corners, no side bar (B)

    # -- frame of a content slide -----------------------------------------------------------------
    def draw_frame(self, s, section: str, title: str, page: int) -> None:
        getattr(self, f"_frame_{self.frame}")(s, section, title, page)

    def _frame_crumb(self, s, section, title, page):
        rect(s, 0, 0, 10, 0.3, fill=self.crumb)
        x = 0.5
        for name in SECTIONS:
            on = name == section
            text(s, x, 0.02, 1.0, 0.26, [name], face=self.font, size=10, bold=on,
                 color=self.accent if on else self.muted, anchor=MIDDLE, margin=0)
            if on:
                rect(s, x, 0.27, 0.42, 0.03, fill=self.accent)
            x += 1.0
        text(s, 6.5, 0.02, 3.0, 0.26, [DECK_NAME], face=self.font, size=10, color=self.muted, align=RIGHT,
             anchor=MIDDLE, margin=0)
        self._title(s, 0.5, 0.4, 9.0, 0.9, title, self.primary)
        self._page(s, page, self.muted)

    def _frame_band(self, s, section, title, page):
        rect(s, 0, 0, 0.12, 1.3, fill=self.hi_line)
        self._title(s, 0.4, 0.3, 9.2, 0.95, title, self.primary)
        rect(s, 0, 5.3, 10, 0.325, fill=self.crumb)
        text(s, 8.6, 5.3, 1.0, 0.325, [str(page)], face=self.font, size=12, bold=True, color=self.primary,
             align=RIGHT, anchor=MIDDLE, margin=0)

    def _frame_bar(self, s, section, title, page):
        rect(s, 0, 0, 10, 1.2, fill=self.dark)
        self._title(s, 0.5, 0.12, 7.7, 0.98, title, "FFFFFF")
        text(s, 8.2, 0.12, 1.3, 0.98, [SECTION_EN[section]], face=self.font, size=11, color=self.on_dark,
             align=RIGHT, anchor=MIDDLE, margin=0)
        self._page(s, page, self.muted)

    def _title(self, s, x, y, w, h, title, color):
        text(s, x, y, w, h, [title], face=self.head_font, size=self.title_size, bold=True, color=color,
             anchor=MIDDLE, line_spacing=1.0)

    def _page(self, s, page, color):
        text(s, 8.9, 5.27, 0.6, 0.25, [str(page)], face=self.font, size=11, color=color, align=RIGHT, margin=0)

    # -- footnote (citation / data source) -------------------------------------------------------
    def draw_cite(self, s, line: str, y: float, w: float) -> None:
        if self.frame == "band" and y >= 5.2:   # the source line lives in the footer band
            text(s, 0.4, 5.3, min(w, 8.1), 0.325, [line], face=self.font, size=10, color=self.muted,
                 anchor=MIDDLE, margin=0)
        else:
            text(s, 0.5, y, w, 0.25, [line], face=self.font, size=10, color=self.muted, margin=0)

    def draw_page_on_dark(self, s, page: int) -> None:
        text(s, 8.9, 5.27, 0.6, 0.25, [str(page)], face=self.font, size=11, color=self.on_dark, align=RIGHT,
             margin=0)


THEMES = {
    "a": Theme("a", "crumb", primary="1F4E79", accent="2E75B6", ink="2D2D2D", muted="6B6B6B", rule="CCCCCC",
               hi="FFF2CC", hi_line="E6C800", pale="EEF4FA", crumb="F0F4F8", grid="E5E7EB", dimmed="A9B4C2",
               background="FFFFFF", dark="1F4E79", on_dark="A0BBDD", on_dark_soft="CADCFC"),
    "b": Theme("b", "band", primary="2F6E6D", accent="3C8C8B", ink="2C2C2C", muted="5F6670", rule="C9D9D9",
               hi="FDE4E4", hi_line="E5484D", pale="EEF6F6", crumb="E3F0F0", grid="E5E7EB", dimmed="B5CDCC",
               background="FFFFFF", dark="2F6E6D", on_dark="CFE7E6", on_dark_soft="E6F3F2", title_size=24,
               rounded=True),
    "c": Theme("c", "bar", primary="1E2761", accent="0173B2", ink="1A1A2E", muted="666675", rule="D0D0D0",
               hi="F8E7CF", hi_line="DE8F05", pale="E4EEF5", crumb="E9ECF2", grid="E2E4EA", dimmed="B8C0D0",
               background="F8F9FA", dark="1E2761", on_dark="B8C0E0", on_dark_soft="D9DCEB",
               font="Calibri", head_font="Georgia", title_size=20),
}
