"""Lab-based risk check - logistic regression trained on the Pima Indians Diabetes data (5 measurements)."""
from __future__ import annotations

import numpy as np
import streamlit as st

from core import labels as labels_mod, models, scores, ui, viz

t = ui.t
feat = ui.feat


def _glucose_input(box) -> float | None:
    """2-hour OGTT glucose in mg/dL, or None when the person has no result."""
    unit = ui.choice("radio", t("glucose_unit"), ["mgdl", "mmol"], "glu_unit", format_func=lambda k: t("unit_" + k),
                     container=box, horizontal=True)
    has = ui.keep("toggle", t("pm_has_glu"), "pm_has_glu", True, container=box)
    if not has:
        return None
    if unit == "mgdl":
        return float(ui.num(t("pm_glu_label") + " (mg/dL)", "pm_glu_mgdl", 120.0, 40.0, 500.0, 1.0,
                            container=box, help=t("pm_glu_help"), format="%.0f"))
    v = ui.num(t("pm_glu_label") + " (mmol/L)", "pm_glu_mmol", 6.7, 2.2, 27.8, 0.1, container=box,
               help=t("pm_glu_help"), format="%.1f")
    return scores.mmol_to_mgdl(float(v))


def render():
    st.title("🧪 " + t("lab_title"))
    st.write(t("lab_intro"))
    ui.safety_note()
    st.info("♀️ " + t("pm_women_only"))

    f = ui.fitted("pima")
    typical = dict(zip(f.cols, f.model.named_steps["impute"].statistics_))

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("👤 " + t("about_you"))
        age = ui.num(t("age_years"), "age", 35, 21, 100, 1, help=t("pm_age_help"))
        preg = ui.num(t("pm_preg_label"), "pm_preg", 0, 0, 20, 1, help=t("pm_preg_help"))
        bmi = ui.bmi_input()
    with c2:
        st.subheader("🩸 " + t("lab_values"))
        glucose = _glucose_input(st)
        ped_known = ui.keep("toggle", t("pm_ped_known"), "pm_ped_known", False, help=t("pm_ped_help"))
        ped = ui.num(feat("DiabetesPedigreeFunction"), "pm_ped", 0.37, 0.05, 2.5, 0.01, format="%.2f") if ped_known else None
        if not ped_known:
            st.caption(t("typical_note", value=f"{typical['DiabetesPedigreeFunction']:.2f}"))

    if glucose is None:
        st.warning("ℹ️ " + t("pm_no_glucose"))
        st.page_link("views/lifestyle_check.py", label=t("nav_lifestyle") + " →")
        st.page_link("views/idrs.py", label=t("nav_idrs") + " →")
        return
    if age > 81:
        st.caption("⚠️ " + t("pm_age_outside"))

    row = {"Pregnancies": preg, "Glucose": glucose, "BMI": bmi, "DiabetesPedigreeFunction": ped, "Age": age}
    unknown = [k for k, v in row.items() if v is None]
    row = {k: (np.nan if v is None else float(v)) for k, v in row.items()}
    p = f.predict(row)
    base = f.base_rate
    band = models.risk_band(p, base)

    st.divider()
    st.subheader("📊 " + t("your_result"))
    r1, r2 = st.columns([2, 3], gap="large")
    with r1:
        ui.risk_box(ui.pct(p), t("pm_result_label"), band, t(band + "_desc", avg=ui.pct(base)))
    with r2:
        ui.chart(viz.risk_vs_average(p, base, t("you"), t("avg_in_data"), t("compare_title")), "pm_cmp")

    labs = scores.classify_labs(ogtt=glucose)
    ogtt_band = labs["tests"]["ogtt"]["band"]
    msg = t("ogtt_" + ogtt_band, value=f"{glucose:.0f}")
    {"diabetes": st.error, "prediabetes": st.warning}.get(ogtt_band, st.success)("🩺 " + msg)
    for flag in labs["flags"]:
        st.error("🚨 " + t(flag))

    # ---------------------------------------------------------------- reasons
    st.subheader("🔍 " + t("reasons_title"))
    ex = models.explain(f, row)
    labels = [labels_mod.answer(r.feature, r.value, ui.lang(), "pima", r.feature in unknown)
              for r in ex.itertuples()]
    ui.chart(viz.contributions(ex, labels, t("reasons_chart"), t("reasons_axis")), "pm_reasons")
    st.caption(t("reasons_note", avg=ui.pct(models.average_person_risk(f))))

    # ---------------------------------------------------------------- what-if
    st.subheader("🔁 " + t("whatif_title"))
    st.caption(t("whatif_note"))
    w1, w2 = st.columns(2, gap="large")
    with w1:
        d_bmi = ui.keep("slider", t("whatif_bmi"), "pm_w_bmi", 0.0, min_value=-10.0, max_value=5.0, step=0.5)
        d_glu = ui.keep("slider", t("whatif_glu"), "pm_w_glu", 0, min_value=-80, max_value=40, step=5)
        new = dict(row)
        new["BMI"] = max(12.0, bmi + d_bmi)
        new["Glucose"] = max(40.0, glucose + d_glu)
        p_new = f.predict(new)
        ui.stat_cards([(t("risk_now"), ui.pct(p)), (t("risk_whatif"), ui.pct(p_new)),
                       (t("risk_change"), f"{(p_new - p) * 100:+.1f} pts")])
    with w2:
        curve = ui.choice("radio", t("curve_for"), ["BMI", "Glucose", "Age"], "pm_curve", format_func=feat,
                          horizontal=True)
        grid = {"BMI": np.arange(16, 56, 0.5), "Glucose": np.arange(60, 260, 2), "Age": np.arange(21, 82, 1)}[curve]
        sw = models.sweep(f, row, curve, grid)
        nx = {"BMI": new["BMI"], "Glucose": new["Glucose"], "Age": row["Age"]}[curve]
        ui.chart(viz.sweep(sw, feat(curve), t("curve_title", name=feat(curve)), row[curve], p, nx, p_new,
                           t("you_now"), t("you_whatif"), base, t("avg_in_data")), "pm_sweep")

    ui.save_result("pima", {
        "risk": p, "base": base, "band": band, "ogtt_band": ogtt_band, "glucose": glucose,
        "inputs": {k: (None if k in unknown else v) for k, v in row.items()},
        "reasons": [(r.feature, float(r.value), float(r.contribution), r.feature in unknown) for r in ex.itertuples()],
        "whatif": {"d_bmi": d_bmi, "d_glu": d_glu, "risk": p_new},
        "model": {"auc": f.metrics["auc"], "cv_auc": f.metrics["cv_auc"]},
    })
    ui.report_link()
    with st.expander("ℹ️ " + t("how_it_works")):
        st.write(t("pm_how", auc=f"{f.metrics['auc']:.2f}", cv=f"{f.metrics['cv_auc']:.2f}",
                   n=f"{len(ui.pima()):,}"))
        st.page_link("views/model_lab.py", label=t("nav_model_lab") + " →")


render()
