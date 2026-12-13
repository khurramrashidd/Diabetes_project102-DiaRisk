"""Model lab - compare models on data they never saw, pick a threshold, look inside the decision tree."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import data, models, ui, viz

t = ui.t
feat = ui.feat


def render():
    st.title("🔬 " + t("lab_lab_title"))
    st.write(t("lab_lab_intro"))

    ds = ui.choice("radio", t("dataset"), list(models.DATASETS), "ml_ds", format_func=lambda k: t("ds_" + k + "_short"),
                   horizontal=True)
    fits = {k: ui.fitted(ds, k) for k in models.MODEL_KEYS}
    name = {k: t("model_" + k) for k in models.MODEL_KEYS}

    # ---------------------------------------------------------------- comparison table
    st.subheader("🏁 " + t("ml_compare"))
    rows = []
    for k, f in fits.items():
        m = f.metrics
        rows.append({t("model"): name[k] + (" ⭐" if k == models.RISK_MODEL else ""),
                     "ROC AUC": round(m["auc"], 3),
                     **({t("cv_auc"): f"{m['cv_auc']:.3f} ± {m['cv_auc_sd']:.3f}"} if "cv_auc" in m else {}),
                     t("accuracy_test"): ui.pct(m["accuracy"], 1),
                     t("sensitivity"): ui.pct(m["sensitivity"], 1),
                     t("specificity"): ui.pct(m["specificity"], 1),
                     "Brier": round(m["brier"], 3),
                     t("accuracy_train"): ui.pct(m["train_accuracy"], 1)})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    first = next(iter(fits.values()))
    st.caption(t("ml_split_note", train=f"{first.metrics['n_train']:,}", test=f"{first.metrics['n_test']:,}"))
    st.caption("⭐ " + t("ml_star_note"))
    with st.expander("📖 " + t("ml_terms_t")):
        st.markdown(t("ml_terms_b"))

    ui.chart(viz.roc_lines({name[k]: (models.roc(f), f.metrics["auc"]) for k, f in fits.items()},
                           t("roc_title"), t("fpr"), t("tpr")), f"roc_{ds}")

    # ---------------------------------------------------------------- one model in detail
    st.subheader("🔎 " + t("ml_detail"))
    key = ui.choice("radio", t("model"), list(models.MODEL_KEYS), "ml_model", format_func=name.get, horizontal=True)
    f = fits[key]
    default_thr = 0.5
    thr = ui.keep("slider", t("threshold"), f"ml_thr_{ds}", default_thr, min_value=0.05, max_value=0.95, step=0.01,
                  help=t("threshold_help"))
    m = models.threshold_metrics(f.split.y_test, f.p_test, thr)
    ui.stat_cards([(t("accuracy_test"), ui.pct(m["accuracy"], 1)), (t("sensitivity"), ui.pct(m["sensitivity"], 1)),
                   (t("specificity"), ui.pct(m["specificity"], 1)), (t("ppv"), ui.pct(m["ppv"], 1))])
    st.caption(t("threshold_note", base=ui.pct(f.base_rate, 1)))
    c1, c2 = st.columns(2, gap="large")
    with c1:
        ui.chart(viz.confusion(m, [t("no_diabetes"), t("diabetes")], t("predicted"), t("actual"),
                               t("confusion_title")), f"cm_{ds}_{key}")
    with c2:
        ui.chart(viz.calibration(models.calibration(f), t("calib_title"), t("calib_x"), t("calib_y")),
                 f"cal_{ds}_{key}")
        st.caption(t("calib_note"))

    imp = ui.importance(ds, key)
    ui.chart(viz.hbar([feat(c) for c in imp["feature"]], list(imp["importance"]), t("imp_title"), t("imp_axis")),
             f"imp_{ds}_{key}")
    st.caption(t("imp_note"))

    if key == "tree":
        st.subheader("🌳 " + t("tree_title"))
        st.image(ui.tree_png(ds))
        st.caption(t("tree_note"))

    if key == "lr":
        st.subheader("⚖️ " + t("or_title"))
        o = models.odds_ratios(f)
        st.dataframe(pd.DataFrame({t("answer_col"): [feat(c) for c in o["feature"]],
                                   t("or_col"): o["odds_ratio_per_sd"].round(2),
                                   t("sd_col"): o["sd"].round(2)}), hide_index=True)
        st.caption(t("or_note"))

    # ---------------------------------------------------------------- honesty notes
    st.subheader("🧾 " + t("ml_choices"))
    full = ui.fitted(ds, "lr", full=True)
    left_out = [c for c in models.features(ds, True) if c not in f.cols]
    st.write(t("ml_full_vs_risk", n_full=len(full.cols), auc_full=f"{full.metrics['auc']:.3f}", n=len(f.cols),
               auc=f"{fits['lr'].metrics['auc']:.3f}"))
    st.caption(t("left_out") + ": " + ", ".join(feat(c) for c in left_out))
    st.caption(t("ml_left_out_why_" + ds))
    if ds == "pima":
        v1 = ui.v1_replica()
        st.info("🛠️ " + t("ml_v1", shown=ui.pct(v1["shown"], 1), unseen=ui.pct(v1["unseen"], 1),
                          zeros=int(data.missing_zero_counts(ui.pima_raw()).sum())))


render()
