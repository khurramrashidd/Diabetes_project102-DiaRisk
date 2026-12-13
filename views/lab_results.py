"""Lab result checker - compares results with the ADA diagnostic thresholds."""
from __future__ import annotations

import streamlit as st

from core import scores, ui, viz

t = ui.t

# test -> (pre, dm, track low, track high) in mg/dL (A1C in %)
TRACK = {"a1c": (scores.A1C_PRE, scores.A1C_DM, 4.0, 9.0),
         "fpg": (scores.FPG_PRE, scores.FPG_DM, 60.0, 180.0),
         "ogtt": (scores.OGTT_PRE, scores.OGTT_DM, 80.0, 280.0)}


def _glucose(label: str, key: str, unit: str, default_mgdl: float, box) -> float:
    if unit == "mgdl":
        return float(ui.num(f"{label} (mg/dL)", key + "_mgdl", default_mgdl, 20.0, 800.0, 1.0, container=box,
                              format="%.0f"))
    v = ui.num(f"{label} (mmol/L)", key + "_mmol", round(default_mgdl / scores.MGDL_PER_MMOLL, 1), 1.1, 44.4, 0.1,
               container=box, format="%.1f")
    return scores.mmol_to_mgdl(float(v))


def render():
    st.title("📋 " + t("labs_title"))
    st.write(t("labs_intro"))
    ui.safety_note()

    unit = ui.choice("radio", t("glucose_unit"), ["mgdl", "mmol"], "glu_unit", format_func=lambda k: t("unit_" + k),
                     horizontal=True)
    c1, c2 = st.columns(2, gap="large")
    vals = {}
    with c1:
        if ui.keep("checkbox", t("have_a1c"), "lr_has_a1c", True):
            vals["a1c"] = float(ui.num(t("test_a1c") + " (%)", "lr_a1c", 5.6, 3.0, 20.0, 0.1, help=t("a1c_help"), format="%.1f"))
            st.caption(t("a1c_ifcc", v=f"{scores.a1c_to_mmolmol(vals['a1c']):.0f}"))
        if ui.keep("checkbox", t("have_fpg"), "lr_has_fpg", True):
            vals["fpg"] = _glucose(t("test_fpg"), "lr_fpg", unit, 95.0, st)
            st.caption(t("fpg_help"))
    with c2:
        if ui.keep("checkbox", t("have_ogtt"), "lr_has_ogtt", False):
            vals["ogtt"] = _glucose(t("test_ogtt"), "lr_ogtt", unit, 130.0, st)
            st.caption(t("ogtt_help"))
        symptoms = False
        if ui.keep("checkbox", t("have_random"), "lr_has_random", False):
            vals["random"] = _glucose(t("test_random"), "lr_random", unit, 140.0, st)
            symptoms = ui.keep("checkbox", t("symptoms_q"), "lr_symptoms", False, help=t("symptoms_help"))

    res = scores.classify_labs(a1c=vals.get("a1c"), fpg=vals.get("fpg"), ogtt=vals.get("ogtt"),
                               random_glucose=vals.get("random"), symptoms=symptoms)
    st.divider()
    st.subheader("📊 " + t("your_result"))
    for flag in res["flags"]:
        st.error("🚨 " + t(flag))
    overall = res["overall"]
    if overall == "none":
        st.info(t("labs_none"))
        return
    ui.risk_box(t("labs_overall_" + overall), t("labs_overall_label"), overall)
    st.write(t("labs_advice_" + overall))

    def show(test, v):
        if test == "a1c":
            return f"{v:.1f}%"
        return f"{v:.0f} mg/dL" if unit == "mgdl" else f"{scores.mgdl_to_mmol(v):.1f} mmol/L"

    cells = [(t("test_" + k), show(k, v["value"]), t("band_" + v["band"])) for k, v in res["tests"].items()]
    ui.stat_cards(cells)
    rows = [{"label": t("test_" + k), "value": res["tests"][k]["value"], "text": show(k, res["tests"][k]["value"]),
             "pre": TRACK[k][0], "dm": TRACK[k][1], "lo": TRACK[k][2], "hi": TRACK[k][3]}
            for k in ("a1c", "fpg", "ogtt") if k in res["tests"]]
    if rows:
        zones = {z: t("band_" + z) for z in ("normal", "prediabetes", "diabetes")}
        ui.chart(viz.lab_bands(rows, t("labs_chart"), zones), "lab_bands")
    with st.expander("📏 " + t("labs_thresholds_t"), expanded=False):
        st.markdown(t("labs_thresholds_b"))

    ui.save_result("labs", {"overall": overall, "flags": res["flags"], "unit": unit, "symptoms": symptoms,
                            "tests": {k: dict(v) for k, v in res["tests"].items()}})
    ui.report_link()


render()
