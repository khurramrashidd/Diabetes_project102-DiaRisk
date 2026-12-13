"""Data explorer - who has diabetes in the two datasets, by age, weight and habits."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import data, scores, ui, viz

t = ui.t
feat = ui.feat


def _rates(df: pd.DataFrame, by: pd.Series, order: list) -> tuple[list, list, list]:
    g = df.groupby(by, observed=True)["Outcome"].agg(["mean", "size"]).reindex(order).dropna()
    return list(g.index), list(g["mean"]), [int(n) for n in g["size"]]


def _bmi_bands(bmi: pd.Series) -> pd.Series:
    return bmi.map(lambda v: t(scores.bmi_band(v)) if pd.notna(v) else None)


def pima_section():
    raw, df = ui.pima_raw(), ui.pima()
    zeros = data.missing_zero_counts(raw)
    ui.stat_cards([(t("people"), f"{len(df):,}"), (t("with_diabetes"), ui.pct(df["Outcome"].mean(), 1)),
                   (t("median_age"), f"{df['Age'].median():.0f}"), (t("zeros_found"), f"{int(zeros.sum()):,}")])
    st.caption(t("pima_about"))

    c1, c2 = st.columns(2, gap="large")
    with c1:
        ui.chart(viz.hbar([feat(c) for c in zeros.index], [int(v) for v in zeros.values], t("zeros_title"),
                          t("rows"), fmt="{:,.0f}", color="#C98712"), "ex_zeros")
        st.caption(t("zeros_note"))
    with c2:
        col = ui.choice("selectbox", t("measurement"), list(data.PIMA_FEATURES), "ex_pima_col", default="Glucose",
                        format_func=feat)
        ui.chart(viz.hist_by_outcome(df, col, (t("no_diabetes"), t("diabetes")), t("hist_title", name=feat(col)),
                                     feat(col), t("share_of_group")), "ex_hist")

    c3, c4 = st.columns(2, gap="large")
    ages = pd.cut(df["Age"], [20, 29, 39, 49, 120], labels=["21-29", "30-39", "40-49", "50+"])
    x, r, n = _rates(df, ages, ["21-29", "30-39", "40-49", "50+"])
    with c3:
        ui.chart(viz.rate_bars(x, r, n, t("rate_by_age"), t("age_years"), t("with_diabetes"),
                               df["Outcome"].mean(), t("average")), "ex_p_age")
    order = [t(k) for k in ("bmi_under", "bmi_normal", "bmi_over", "bmi_obese")]
    x, r, n = _rates(df, _bmi_bands(df["BMI"]), order)
    with c4:
        ui.chart(viz.rate_bars(x, r, n, t("rate_by_bmi"), t("bmi_band_who"), t("with_diabetes"),
                               df["Outcome"].mean(), t("average")), "ex_p_bmi")
    st.caption("⚠️ " + t("small_groups_note"))


def brfss_section():
    df = ui.brfss()
    base = df["Outcome"].mean()
    ui.stat_cards([(t("people"), f"{len(df):,}"), (t("with_diabetes"), ui.pct(base, 1)),
                   (t("f_HighBP"), ui.pct(df["HighBP"].mean(), 1)),
                   (t("f_PhysActivity"), ui.pct(df["PhysActivity"].mean(), 1))])
    st.caption(t("brfss_about"))

    c1, c2 = st.columns(2, gap="large")
    x, r, n = _rates(df, df["Age"], list(range(1, 14)))
    with c1:
        ui.chart(viz.rate_bars([data.BRFSS_AGE[int(c)] for c in x], r, n, t("rate_by_age"), t("age_years"),
                               t("with_diabetes"), base, t("average"), line=True), "ex_b_age")
    order = [t(k) for k in ("bmi_under", "bmi_normal", "bmi_over", "bmi_obese")]
    x, r, n = _rates(df, _bmi_bands(df["BMI"].astype(float)), order)
    with c2:
        ui.chart(viz.rate_bars(x, r, n, t("rate_by_bmi"), t("bmi_band_who"), t("with_diabetes"), base, t("average")),
                 "ex_b_bmi")

    c3, c4 = st.columns(2, gap="large")
    with c3:
        picks = ui.choice("multiselect", t("compare_answers"), data.BRFSS_BINARY, "ex_answers",
                          default=["HighBP", "HighChol", "PhysActivity", "HvyAlcoholConsump"], format_func=feat)
        if picks:
            yes = [df.loc[df[c] == 1, "Outcome"].mean() for c in picks]
            no = [df.loc[df[c] == 0, "Outcome"].mean() for c in picks]
            ui.chart(viz.grouped_rate([feat(c) for c in picks], {t("answer_yes"): yes, t("answer_no"): no},
                                      t("rate_by_answer"), t("with_diabetes")), "ex_b_ans")
    with c4:
        by = ui.choice("radio", t("group_by"), ["GenHlth", "Income", "Education", "Sex"], "ex_by", format_func=feat,
                       horizontal=True)
        fmt = {"GenHlth": lambda c: t(f"genhlth_{c}"), "Income": lambda c: data.BRFSS_INCOME[c],
               "Education": lambda c: t(f"edu_{c}"), "Sex": lambda c: t("sex_male" if c == 1 else "sex_female")}[by]
        x, r, n = _rates(df, df[by], sorted(df[by].unique()))
        ui.chart(viz.rate_bars([fmt(int(c)) for c in x], r, n, t("rate_by", name=feat(by)), feat(by),
                               t("with_diabetes"), base, t("average")), "ex_b_by")
        if by == "Income":
            st.caption(t("income_note"))
    st.info("🧭 " + t("assoc_note"))


def render():
    st.title("📊 " + t("explorer_title"))
    st.write(t("explorer_intro"))
    ds = ui.choice("radio", t("dataset"), ["pima", "brfss"], "ex_ds", format_func=lambda k: t("ds_" + k + "_short"),
                   horizontal=True)
    pima_section() if ds == "pima" else brfss_section()


render()
