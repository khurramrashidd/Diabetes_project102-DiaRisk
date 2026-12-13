"""Plotly figures for the UI and Matplotlib PNGs for reports / the decision-tree drawing."""
from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402

from .branding import BRAND  # noqa: E402

GRID = "#e5e7eb"
PALETTE = ["#0F4784", "#F2A93B", "#2E8B57", "#C8423B", "#8E6CC0", "#1B9AAA", "#B07A10", "#5B6B7A"]
UP, DOWN = "#C8423B", "#2E8B57"                         # raises risk / lowers risk
ZONES = {"normal": "#D8EFE0", "prediabetes": "#FBE7C2", "diabetes": "#F6D0CD"}
ZONE_EDGE = {"normal": "#2E8B57", "prediabetes": "#C98712", "diabetes": "#C8423B"}


def _layout(fig: go.Figure, height: int = 360, title: str | None = None) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=44 if title else 12, b=10),
        title=dict(text=title, x=0.01, font=dict(size=15)) if title else None,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, Noto Sans, Noto Sans Devanagari, sans-serif", color=BRAND["ink"]),
    )
    return fig


# ---------------------------------------------------------------- risk checks
def risk_vs_average(p: float, base: float, you: str, avg: str, title: str) -> go.Figure:
    fig = go.Figure(go.Bar(
        x=[p * 100, base * 100], y=[you, avg], orientation="h",
        marker_color=[UP if p > 1.5 * base else ("#C98712" if p >= 0.5 * base else DOWN), "#9AA9B8"],
        text=[f"{p * 100:.0f}%", f"{base * 100:.0f}%"], textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
    fig.update_xaxes(range=[0, 105], ticksuffix="%", gridcolor=GRID)
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, height=190, title=title)


def contributions(df: pd.DataFrame, labels: list[str], title: str, axis: str, top: int = 8) -> go.Figure:
    """df from models.explain (sorted by size). labels: one display label per row of df."""
    d = df.head(top).iloc[::-1]
    lab = list(labels)[:top][::-1]
    c = d["contribution"].to_numpy()
    fig = go.Figure(go.Bar(
        x=c, y=lab, orientation="h", marker_color=[UP if v > 0 else DOWN for v in c],
        text=[f"{v:+.2f}" for v in c], textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:+.2f}<extra></extra>"))
    lim = max(0.5, float(np.abs(c).max()) * 1.35) if len(c) else 1
    fig.update_xaxes(range=[-lim, lim], zeroline=True, zerolinecolor="#94a3b8", zerolinewidth=2, gridcolor=GRID,
                     title=axis)
    return _layout(fig, height=max(240, 46 * len(d) + 90), title=title)


def sweep(df: pd.DataFrame, x_title: str, title: str, now_x: float, now_p: float, new_x: float | None = None,
          new_p: float | None = None, now_label: str = "", new_label: str = "", base: float | None = None,
          base_label: str = "") -> go.Figure:
    fig = go.Figure(go.Scatter(x=df["value"], y=df["risk"] * 100, mode="lines", line=dict(color=BRAND["primary"],
                    width=3), hovertemplate=f"{x_title}: %{{x:.1f}}<br>%{{y:.1f}}%<extra></extra>", showlegend=False))
    if base is not None:
        fig.add_hline(y=base * 100, line_dash="dot", line_color="#9AA9B8", annotation_text=base_label,
                      annotation_position="top left")
    fig.add_trace(go.Scatter(x=[now_x], y=[now_p * 100], mode="markers", name=now_label,
                             marker=dict(size=13, color=BRAND["accent"], line=dict(color="#1b1300", width=1.5))))
    if new_x is not None and new_p is not None and (abs(new_x - now_x) > 1e-9):
        fig.add_trace(go.Scatter(x=[new_x], y=[new_p * 100], mode="markers", name=new_label,
                                 marker=dict(size=13, color=DOWN if new_p < now_p else UP, symbol="diamond",
                                             line=dict(color="#fff", width=1.5))))
    fig.update_yaxes(ticksuffix="%", gridcolor=GRID, rangemode="tozero")
    fig.update_xaxes(title=x_title, gridcolor=GRID)
    fig.update_layout(legend=dict(orientation="h", y=-0.28, x=0))
    return _layout(fig, height=330, title=title)


def lab_bands(rows: list[dict], title: str, zone_names: dict) -> go.Figure:
    """rows: {label, value, pre, dm, lo, hi} - one horizontal track per test with coloured ADA zones."""
    fig = go.Figure()
    for i, r in enumerate(rows):
        y = i
        span = [(r["lo"], r["pre"], "normal"), (r["pre"], r["dm"], "prediabetes"), (r["dm"], r["hi"], "diabetes")]
        for a, b, z in span:
            fig.add_shape(type="rect", x0=(a - r["lo"]) / (r["hi"] - r["lo"]) * 100,
                          x1=(b - r["lo"]) / (r["hi"] - r["lo"]) * 100, y0=y - .32, y1=y + .32,
                          fillcolor=ZONES[z], line=dict(color=ZONE_EDGE[z], width=1), layer="below")
        pos = (min(max(r["value"], r["lo"]), r["hi"]) - r["lo"]) / (r["hi"] - r["lo"]) * 100
        fig.add_trace(go.Scatter(x=[pos], y=[y], mode="markers+text", text=[r["text"]], textposition="top center",
                                 marker=dict(size=16, color=BRAND["primary"], symbol="diamond",
                                             line=dict(color="#fff", width=2)),
                                 hovertemplate=f"{r['label']}: {r['text']}<extra></extra>", showlegend=False))
    for z in ("normal", "prediabetes", "diabetes"):
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=zone_names[z],
                                 marker=dict(size=12, color=ZONES[z], symbol="square",
                                             line=dict(color=ZONE_EDGE[z], width=1))))
    fig.update_yaxes(tickvals=list(range(len(rows))), ticktext=[r["label"] for r in rows], range=[-.7, len(rows) - .3],
                     showgrid=False)
    fig.update_xaxes(visible=False, range=[0, 100])
    fig.update_layout(legend=dict(orientation="h", y=-0.12, x=0))
    return _layout(fig, height=110 + 70 * len(rows), title=title)


def idrs_parts(parts: dict, labels: dict, maxima: dict, title: str) -> go.Figure:
    keys = list(parts)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=[labels[k] for k in keys], x=[maxima[k] for k in keys], orientation="h",
                         marker_color="#E3E8F0", hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Bar(y=[labels[k] for k in keys], x=[parts[k] for k in keys], orientation="h",
                         marker_color=[UP if parts[k] == maxima[k] and parts[k] else
                                       ("#C98712" if parts[k] else DOWN) for k in keys],
                         text=[f"{parts[k]} / {maxima[k]}" for k in keys], textposition="outside",
                         cliponaxis=False, showlegend=False, hovertemplate="%{y}: %{x}<extra></extra>"))
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(range=[0, 36], gridcolor=GRID)
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, height=260, title=title)


# ---------------------------------------------------------------- model lab
def roc_lines(curves: dict, title: str, x_title: str, y_title: str) -> go.Figure:
    """curves: name -> (roc DataFrame, auc)."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color="#9AA9B8", dash="dot"),
                             hoverinfo="skip", showlegend=False))
    for i, (name, (df, auc)) in enumerate(curves.items()):
        fig.add_trace(go.Scatter(x=df["fpr"], y=df["tpr"], mode="lines", name=f"{name} · AUC {auc:.3f}",
                                 line=dict(color=PALETTE[i % len(PALETTE)], width=2.6)))
    fig.update_xaxes(title=x_title, range=[0, 1], gridcolor=GRID)
    fig.update_yaxes(title=y_title, range=[0, 1.02], gridcolor=GRID)
    fig.update_layout(legend=dict(orientation="h", y=-0.25, x=0))
    return _layout(fig, height=420, title=title)


def confusion(m: dict, labels: list[str], x_title: str, y_title: str, title: str) -> go.Figure:
    z = [[m["tn"], m["fp"]], [m["fn"], m["tp"]]]
    total = sum(sum(r) for r in z) or 1
    text = [[f"{v:,}<br>({v / total:.0%})" for v in r] for r in z]
    fig = go.Figure(go.Heatmap(z=z, x=labels, y=labels, colorscale="Blues", showscale=False, text=text,
                               texttemplate="%{text}", hovertemplate="%{y} → %{x}: %{z:,}<extra></extra>"))
    fig.update_xaxes(title=x_title, side="bottom")
    fig.update_yaxes(title=y_title, autorange="reversed")
    return _layout(fig, height=330, title=title)


def calibration(df: pd.DataFrame, title: str, x_title: str, y_title: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 100], y=[0, 100], mode="lines", line=dict(color="#9AA9B8", dash="dot"),
                             hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=df["predicted"] * 100, y=df["observed"] * 100, mode="lines+markers",
                             line=dict(color=BRAND["primary"], width=2.6), marker=dict(size=8),
                             customdata=df["n"], showlegend=False,
                             hovertemplate="%{x:.0f}% → %{y:.0f}% (n=%{customdata})<extra></extra>"))
    hi = float(max(df["predicted"].max(), df["observed"].max()) * 100 * 1.1)
    fig.update_xaxes(title=x_title, range=[0, max(hi, 10)], ticksuffix="%", gridcolor=GRID)
    fig.update_yaxes(title=y_title, range=[0, max(hi, 10)], ticksuffix="%", gridcolor=GRID)
    return _layout(fig, height=330, title=title)


def hbar(labels: list[str], values: list[float], title: str, x_title: str = "", fmt: str = "{:.3f}",
         color: str | None = None) -> go.Figure:
    fig = go.Figure(go.Bar(x=values[::-1], y=labels[::-1], orientation="h",
                           marker_color=color or BRAND["primary"], text=[fmt.format(v) for v in values[::-1]],
                           textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x}<extra></extra>"))
    top = max([abs(v) for v in values] + [1e-9])
    fig.update_xaxes(title=x_title, gridcolor=GRID, range=[min(0, min(values) * 1.3), top * 1.3])
    return _layout(fig, height=max(240, 30 * len(values) + 90), title=title)


# ---------------------------------------------------------------- data explorer
def hist_by_outcome(df: pd.DataFrame, col: str, names: tuple[str, str], title: str, x_title: str,
                    y_title: str) -> go.Figure:
    fig = go.Figure()
    for val, name, color in ((0, names[0], DOWN), (1, names[1], UP)):
        s = df.loc[df["Outcome"] == val, col].dropna()
        fig.add_trace(go.Histogram(x=s, name=name, marker_color=color, opacity=0.6, histnorm="percent",
                                   nbinsx=30))
    fig.update_layout(barmode="overlay", legend=dict(orientation="h", y=-0.22, x=0))
    fig.update_xaxes(title=x_title, gridcolor=GRID)
    fig.update_yaxes(title=y_title, ticksuffix="%", gridcolor=GRID)
    return _layout(fig, height=360, title=title)


def rate_bars(x: list[str], rate: list[float], n: list[int], title: str, x_title: str, y_title: str,
              base: float | None = None, base_label: str = "", line: bool = False) -> go.Figure:
    values = [r * 100 for r in rate]
    if line:
        trace = go.Scatter(x=x, y=values, mode="lines+markers", line=dict(color=BRAND["primary"], width=3),
                           marker=dict(size=8), customdata=n,
                           hovertemplate="%{x}: %{y:.1f}% (n=%{customdata:,})<extra></extra>")
    else:
        trace = go.Bar(x=x, y=values, marker_color=BRAND["primary"], customdata=n,
                       text=[f"{v:.1f}%" for v in values], textposition="outside", cliponaxis=False,
                       hovertemplate="%{x}: %{y:.1f}% (n=%{customdata:,})<extra></extra>")
    fig = go.Figure(trace)
    if base is not None:
        fig.add_hline(y=base * 100, line_dash="dot", line_color=BRAND["accent"], line_width=2,
                      annotation_text=base_label, annotation_position="top left")
    fig.update_yaxes(title=y_title, ticksuffix="%", gridcolor=GRID, rangemode="tozero")
    fig.update_xaxes(title=x_title, type="category")
    return _layout(fig, height=360, title=title)


def grouped_rate(cats: list[str], groups: dict, title: str, y_title: str) -> go.Figure:
    """groups: name -> list of rates (one per cat)."""
    fig = go.Figure()
    for i, (name, rates) in enumerate(groups.items()):
        fig.add_trace(go.Bar(x=cats, y=[r * 100 for r in rates], name=name, marker_color=PALETTE[i % len(PALETTE)],
                             text=[f"{r * 100:.1f}%" for r in rates], textposition="outside", cliponaxis=False))
    fig.update_layout(barmode="group", legend=dict(orientation="h", y=-0.22, x=0))
    fig.update_yaxes(title=y_title, ticksuffix="%", gridcolor=GRID, rangemode="tozero")
    return _layout(fig, height=360, title=title)


# ---------------------------------------------------------------- PNGs (English labels: report fonts are Latin)
def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def contributions_png(labels: list[str], values: list[float], title: str) -> bytes:
    labels, values = labels[::-1], values[::-1]
    fig, ax = plt.subplots(figsize=(7.2, 0.42 * len(values) + 1.1))
    ax.barh(labels, values, color=[UP if v > 0 else DOWN for v in values])
    lim = max(0.5, max(abs(v) for v in values) * 1.3) if values else 1
    ax.set_xlim(-lim, lim)
    ax.axvline(0, color="#94a3b8", lw=1.2)
    for i, v in enumerate(values):
        ax.text(v + (0.02 * lim if v >= 0 else -0.02 * lim), i, f"{v:+.2f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=8)
    ax.set_xlabel("<- lowers risk        push on risk (log-odds)        raises risk ->", fontsize=8)
    ax.set_title(title, fontsize=10, loc="left", color=BRAND["primary"])
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8)
    return _png(fig)


def tree_png(tree, feature_names: list[str], class_names: list[str]) -> bytes:
    from sklearn.tree import plot_tree
    fig, ax = plt.subplots(figsize=(22, 9))
    plot_tree(tree, feature_names=feature_names, class_names=class_names, filled=True, rounded=True,
              impurity=False, proportion=True, precision=2, fontsize=9, ax=ax)
    return _png(fig)
