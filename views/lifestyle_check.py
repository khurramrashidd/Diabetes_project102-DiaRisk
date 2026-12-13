"""Lifestyle risk check - logistic regression on 253,680 US adults (CDC BRFSS 2015), no lab tests needed."""
from __future__ import annotations

import numpy as np
import streamlit as st

from core import data, labels as labels_mod, models, ui, viz

t = ui.t
feat = ui.feat

YES_NO = [("HighBP", False), ("HighChol", False), ("Stroke", False), ("HeartDiseaseorAttack", False),
          ("DiffWalk", False), ("PhysActivity", True), ("Fruits", True), ("Veggies", True)]


def render():
    st.title("🏃 " + t("life_title"))
    st.write(t("life_intro"))
    ui.safety_note()

    f = ui.fitted("brfss")

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("👤 " + t("about_you"))
        sex = ui.choice("radio", t("sex"), ["female", "male"], "sex", format_func=lambda k: t("sex_" + k),
                        horizontal=True)
        age = ui.num(t("age_years"), "age", 35, 18, 100, 1)
        bmi = ui.bmi_input()
        gen = ui.choice("selectbox", t("q_GenHlth"), [1, 2, 3, 4, 5], "ls_gen", default=3,
                        format_func=lambda k: t(f"genhlth_{k}"))
    with c2:
        st.subheader("🩺 " + t("health_questions"))
        answers = {}
        for name, default in YES_NO:
            answers[name] = ui.keep("toggle", t("q_" + name), "ls_" + name, default, help=t("qh_" + name))

    row = {k: float(v) for k, v in answers.items()}
    row.update({"BMI": float(round(bmi)), "Sex": 1.0 if sex == "male" else 0.0, "Age": float(data.age_to_code(age)),
                "GenHlth": float(gen)})
    p = f.predict(row)
    base = f.base_rate
    band = models.risk_band(p, base)

    st.divider()
    st.subheader("📊 " + t("your_result"))
    r1, r2 = st.columns([2, 3], gap="large")
    with r1:
        ui.risk_box(ui.pct(p), t("life_result_label"), band, t(band + "_desc", avg=ui.pct(base)))
    with r2:
        ui.chart(viz.risk_vs_average(p, base, t("you"), t("avg_in_data"), t("compare_title")), "ls_cmp")
    st.caption("ℹ️ " + t("life_result_note"))

    # ---------------------------------------------------------------- reasons
    st.subheader("🔍 " + t("reasons_title"))
    ex = models.explain(f, row)

    labels = [labels_mod.answer(r.feature, r.value, ui.lang(), "brfss") for r in ex.itertuples()]
    ui.chart(viz.contributions(ex, labels, t("reasons_chart"), t("reasons_axis")), "ls_reasons")
    st.caption(t("reasons_note", avg=ui.pct(models.average_person_risk(f))))
    with st.expander("🚭 " + t("life_left_out_t")):
        st.write(t("life_left_out_b"))

    # ---------------------------------------------------------------- what-if
    st.subheader("🔁 " + t("whatif_title"))
    st.caption(t("whatif_note"))
    w1, w2 = st.columns(2, gap="large")
    with w1:
        d_bmi = ui.keep("slider", t("whatif_bmi"), "ls_w_bmi", 0.0, min_value=-10.0, max_value=5.0, step=0.5)
        new = dict(row)
        new["BMI"] = float(max(12, round(bmi + d_bmi)))
        changes = []
        for name in ("PhysActivity", "Fruits", "Veggies"):
            if not answers[name]:
                if ui.keep("checkbox", t("whatif_" + name), "ls_w_" + name, True):
                    new[name] = 1.0
                    changes.append(name)
        p_new = f.predict(new)
        ui.stat_cards([(t("risk_now"), ui.pct(p)), (t("risk_whatif"), ui.pct(p_new)),
                       (t("risk_change"), f"{(p_new - p) * 100:+.1f} pts")])
    with w2:
        curve = ui.choice("radio", t("curve_for"), ["BMI", "Age"], "ls_curve", format_func=feat, horizontal=True)
        if curve == "BMI":
            sw = models.sweep(f, row, "BMI", np.arange(16, 56, 1.0))
            now_x, new_x, x_title = row["BMI"], new["BMI"], feat("BMI")
        else:
            sw = models.sweep(f, row, "Age", np.arange(1, 14, 1.0))
            sw["value"] = [data.BRFSS_AGE_LOW[int(c)] for c in sw["value"]]
            now_x = new_x = data.BRFSS_AGE_LOW[int(row["Age"])]
            x_title = t("age_years")
        ui.chart(viz.sweep(sw, x_title, t("curve_title", name=feat(curve)), now_x, p, new_x, p_new, t("you_now"),
                           t("you_whatif"), base, t("avg_in_data")), "ls_sweep")

    ui.save_result("brfss", {
        "risk": p, "base": base, "band": band, "inputs": row, "age_years": age,
        "reasons": [(r.feature, float(r.value), float(r.contribution), False) for r in ex.itertuples()],
        "whatif": {"d_bmi": d_bmi, "changes": changes, "risk": p_new},
        "model": {"auc": f.metrics["auc"]},
    })
    ui.report_link()
    with st.expander("ℹ️ " + t("how_it_works")):
        st.write(t("life_how", auc=f"{f.metrics['auc']:.2f}", n=f"{len(ui.brfss()):,}"))
        st.page_link("views/model_lab.py", label=t("nav_model_lab") + " →")


render()
