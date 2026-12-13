"""Indian Diabetes Risk Score (MDRF-IDRS) - four questions, no blood test, no machine learning."""
from __future__ import annotations

import streamlit as st

from core import scores, ui, viz

t = ui.t
MAXIMA = {"age": 30, "waist": 20, "activity": 30, "family": 20}


def render():
    st.title("🇮🇳 " + t("idrs_title"))
    st.write(t("idrs_intro"))
    ui.safety_note()

    c1, c2 = st.columns(2, gap="large")
    with c1:
        age = ui.num(t("age_years"), "age", 35, 18, 100, 1)
        sex = ui.choice("radio", t("sex"), ["female", "male"], "sex", format_func=lambda k: t("sex_" + k),
                        horizontal=True)
        unit = ui.choice("radio", t("waist_unit"), ["cm", "inch"], "waist_unit", format_func=lambda k: t("unit_" + k),
                         horizontal=True)
        if unit == "cm":
            waist = float(ui.num(t("waist_cm"), "waist_cm", 85.0, 40.0, 200.0, 0.5, help=t("waist_help"), format="%.1f"))
        else:
            waist = 2.54 * float(ui.num(t("waist_in"), "waist_in", 33.5, 16.0, 80.0, 0.5, help=t("waist_help"), format="%.1f"))
            st.caption(t("waist_in_cm", cm=f"{waist:.1f}"))
    with c2:
        activity = ui.choice("radio", t("idrs_activity_q"), ["both", "one", "none"], "idrs_activity", default="one",
                             format_func=lambda k: t("idrs_act_" + k))
        family = ui.choice("radio", t("idrs_family_q"), ["none", "one", "both"], "idrs_family",
                           format_func=lambda k: t("idrs_fam_" + k))

    res = scores.idrs(age, waist, sex, activity, family)
    cat = res["category"]

    st.divider()
    st.subheader("📊 " + t("your_result"))
    r1, r2 = st.columns([2, 3], gap="large")
    with r1:
        ui.risk_box(f"{res['total']} / 100", t("idrs_result_label"), cat, t("idrs_cat_" + cat))
    with r2:
        labels = {k: t("idrs_part_" + k) for k in MAXIMA}
        ui.chart(viz.idrs_parts(res["parts"], labels, MAXIMA, t("idrs_parts_title")), "idrs_parts")
    {"high": st.error, "moderate": st.warning}.get(cat, st.success)("🩺 " + t("idrs_advice_" + cat))
    st.caption(t("idrs_scale"))

    tips = [k for k in ("waist", "activity") if res["parts"][k] > 0]
    if tips:
        st.subheader("💡 " + t("idrs_tips_title"))
        st.markdown("\n".join(f"- {t('idrs_tip_' + k)}" for k in tips))
        st.caption(t("idrs_tips_note"))

    ui.save_result("idrs", {"total": res["total"], "category": cat, "parts": res["parts"], "age": age, "sex": sex,
                            "waist_cm": waist, "activity": activity, "family": family})
    ui.report_link()
    with st.expander("ℹ️ " + t("how_it_works")):
        st.write(t("idrs_how"))


render()
