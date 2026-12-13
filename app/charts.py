"""Altair charts for the dashboard.

Colours follow the dataviz reference palette: categorical slots 1-3 (blue, orange, aqua) for the three ankle
axes, slot 1 for a single series, a neutral grey band for annotated freezing and the status red for cues (always
named in the legend or caption, never colour alone). Every chart has a hover tooltip.
"""

import altair as alt
import pandas as pd

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
FREEZE_GREY = "#9c9c9c"
CUE_RED = "#ec4647"
MUTED = "#b8c9de"
AXIS_NAMES = {"ankle_fwd": "前後", "ankle_vert": "垂直", "ankle_lat": "左右"}


def _runs(times: pd.Series, flags: pd.Series, step: float) -> pd.DataFrame:
    """Contiguous stretches where `flags` is true, as start/end times (each point covers `step` after it)."""
    flags = flags.astype(bool).reset_index(drop=True)
    times = times.reset_index(drop=True)
    starts = flags & ~flags.shift(fill_value=False)
    ends = flags & ~flags.shift(-1, fill_value=False)
    return pd.DataFrame({"start": times[starts].to_numpy(), "end": times[ends].to_numpy() + step})


def _freeze_band(runs: pd.DataFrame) -> alt.Chart:
    return alt.Chart(runs).mark_rect(color=FREEZE_GREY, opacity=0.25).encode(
        x="start:Q", x2="end:Q", tooltip=[alt.Tooltip("start:Q", title="凍結標註開始 (s)", format=".1f"),
                                          alt.Tooltip("end:Q", title="結束 (s)", format=".1f")])


def waveform(samples: pd.DataFrame, fs: float) -> alt.Chart:
    """The last seconds of the three ankle axes (mg), annotated freezing shaded."""
    long = samples.melt(id_vars=["t_s"], value_vars=list(AXIS_NAMES), var_name="axis", value_name="mg")
    long["軸"] = long["axis"].map(AXIS_NAMES)
    hover = alt.selection_point(fields=["t_s"], nearest=True, on="pointerover", empty=False)
    x = alt.X("t_s:Q", title="錄製時間 (s)", scale=alt.Scale(zero=False, nice=False))
    lines = alt.Chart(long).mark_line(strokeWidth=1.5).encode(
        x=x, y=alt.Y("mg:Q", title="加速度 (mg)"),
        color=alt.Color("軸:N", scale=alt.Scale(domain=list(AXIS_NAMES.values()), range=[BLUE, ORANGE, AQUA]),
                        legend=alt.Legend(orient="top", title=None)))
    rule = alt.Chart(samples).mark_rule(color="gray").encode(
        x="t_s:Q", opacity=alt.condition(hover, alt.value(0.6), alt.value(0)),
        tooltip=[alt.Tooltip("t_s:Q", title="時間 (s)", format=".2f"),
                 *[alt.Tooltip(f"{c}:Q", title=n, format=".0f") for c, n in AXIS_NAMES.items()]],
    ).add_params(hover)
    layers = [_freeze_band(_runs(samples["t_s"], samples["fog"], 1 / fs))] if samples["fog"].any() else []
    return alt.layer(*layers, lines, rule).properties(height=240)


def probability(decisions: pd.DataFrame, *, threshold: float | None, step_s: float, cue_times: pd.Series) -> alt.Chart:
    """Smoothed FoG probability per window against the alarm threshold (none drawn if unknown); annotated freezing
    shaded, cues marked."""
    data = decisions.assign(freeze=decisions["fog_fraction"] > 0)
    hover = alt.selection_point(fields=["t_end_s"], nearest=True, on="pointerover", empty=False)
    x = alt.X("t_end_s:Q", title="錄製時間 (s)", scale=alt.Scale(zero=False, nice=False))
    line = alt.Chart(data).mark_line(color=BLUE, strokeWidth=2).encode(
        x=x, y=alt.Y("smoothed:Q", title="平滑後凍結機率", scale=alt.Scale(domain=[0, 1])))
    points = alt.Chart(data).mark_circle(color=BLUE, size=64).encode(
        x="t_end_s:Q", y="smoothed:Q", opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("t_end_s:Q", title="視窗結束 (s)", format=".1f"),
                 alt.Tooltip("smoothed:Q", title="平滑機率", format=".2f"),
                 alt.Tooltip("probability:Q", title="單窗機率", format=".2f"),
                 alt.Tooltip("fog_fraction:Q", title="真實凍結比例", format=".0%")],
    ).add_params(hover)
    layers = [_freeze_band(_runs(data["t_end_s"] - step_s, data["freeze"], step_s))] if data["freeze"].any() else []
    if len(cue_times):
        cues = pd.DataFrame({"t": cue_times.to_numpy()})
        layers.append(alt.Chart(cues).mark_rule(color=CUE_RED, strokeWidth=2).encode(
            x="t:Q", tooltip=[alt.Tooltip("t:Q", title="提示 (s)", format=".1f")]))
    if threshold is not None:
        layers.append(alt.Chart(pd.DataFrame({"y": [threshold]})).mark_rule(color="gray", strokeDash=[4, 4])
                      .encode(y="y:Q"))
    return alt.layer(*layers, line, points).properties(height=220)


def probability_caption(threshold: float | None) -> str:
    limit = f"虛線＝警報門檻 {threshold:g}；" if threshold is not None else ""
    return f"藍線＝平滑後機率；{limit}紅線＝觸發提示；灰底＝資料集標註的真實凍結。"


def daily_counts(daily: pd.DataFrame, *, week_start, anomalies: set) -> alt.Chart:
    """Freezes per day over the last four weeks; this week and anomaly days told apart by colour and by label."""
    data = daily.reset_index().assign(
        日期=lambda d: pd.to_datetime(d["day"]).dt.strftime("%m/%d"),
        類別=lambda d: ["異常日" if day in anomalies else "本週" if day >= week_start else "先前"
                       for day in d["day"]])
    return alt.Chart(data).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("日期:O", sort=None, title=None, axis=alt.Axis(labelAngle=-90)),
        y=alt.Y("count:Q", title="凍結次數"),
        color=alt.Color("類別:N", scale=alt.Scale(domain=["先前", "本週", "異常日"], range=[MUTED, BLUE, ORANGE]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("日期:O"), alt.Tooltip("count:Q", title="次數"),
                 alt.Tooltip("mean_duration_s:Q", title="平均持續 (s)", format=".1f"), "類別:N"],
    ).properties(height=240)


def counts_bar(counts: dict[str, int], title: str) -> alt.Chart:
    data = pd.DataFrame({"項目": list(counts), "次數": list(counts.values())})
    return alt.Chart(data, title=title).mark_bar(color=BLUE, cornerRadiusEnd=4).encode(
        y=alt.Y("項目:N", sort=None, title=None), x=alt.X("次數:Q", title="次數"),
        tooltip=["項目:N", "次數:Q"]).properties(height=200)
