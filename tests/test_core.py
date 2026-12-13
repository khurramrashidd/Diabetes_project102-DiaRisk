"""Data, models, published scores, reports and translations (no Streamlit)."""
import math
import re
from pathlib import Path

import numpy as np
import pytest

from core import data, i18n, labels, models, report, scores

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- data
def test_pima_zeros_become_missing():
    raw = data.load_pima(raw=True)
    assert raw.shape == (768, 9) and int(raw["Outcome"].sum()) == 268
    zeros = data.missing_zero_counts(raw).to_dict()
    assert zeros == {"Glucose": 5, "BloodPressure": 35, "SkinThickness": 227, "Insulin": 374, "BMI": 11}
    assert sum(zeros.values()) == 652                      # the number quoted in the app
    clean = data.load_pima()
    for col, n in zeros.items():
        assert clean[col].isna().sum() == n
        assert (clean[col] == 0).sum() == 0


def test_brfss_file():
    df = data.load_brfss()
    assert df.shape == (253680, 22)
    assert int(df["Outcome"].sum()) == 35346               # published count for "diabetes"
    assert df["Age"].between(1, 13).all() and df["BMI"].between(12, 98).all()
    assert set(data.BRFSS_FEATURES) <= set(data.BRFSS_ALL)
    assert "HvyAlcoholConsump" in data.BRFSS_LEFT_OUT and "Smoker" in data.BRFSS_LEFT_OUT


@pytest.mark.parametrize("age,code", [(18, 1), (24, 1), (25, 2), (34, 3), (35, 4), (49, 6), (50, 7), (79, 12),
                                      (80, 13), (99, 13)])
def test_age_codes(age, code):
    assert data.age_to_code(age) == code


# ---------------------------------------------------------------- models
@pytest.fixture(scope="module")
def pima_lr():
    return models.fit("pima")


@pytest.fixture(scope="module")
def brfss_lr():
    return models.fit("brfss")


def test_pima_model_honest_metrics(pima_lr):
    m = pima_lr.metrics
    assert m["n_test"] == 192 and m["n_train"] == 576
    assert 0.78 < m["auc"] < 0.9 and 0.8 < m["cv_auc"] < 0.9
    assert pima_lr.cols == data.PIMA_RISK
    assert abs(pima_lr.base_rate - 268 / 768) < 0.01


def test_brfss_model(brfss_lr):
    assert 0.8 < brfss_lr.metrics["auc"] < 0.86
    assert abs(brfss_lr.base_rate - 0.1393) < 0.002
    full = models.fit("brfss", full=True)
    assert full.metrics["auc"] - brfss_lr.metrics["auc"] < 0.01   # leaving answers out costs little


def test_no_harmful_directions(pima_lr, brfss_lr):
    """The risk models must never say a known risk factor lowers risk (or that activity raises it)."""
    for f, up, down in ((pima_lr, ["Glucose", "BMI", "Age", "Pregnancies", "DiabetesPedigreeFunction"], []),
                        (brfss_lr, ["HighBP", "HighChol", "BMI", "Stroke", "HeartDiseaseorAttack", "DiffWalk",
                                    "GenHlth", "Age"], ["PhysActivity", "Fruits", "Veggies"])):
        coef = dict(zip(f.cols, models.odds_ratios(f)["coef"]))
        for c in up:
            assert coef[c] > 0, c
        for c in down:
            assert coef[c] < 0, c


def test_explanation_is_exact(pima_lr, brfss_lr):
    rows = [(pima_lr, {"Pregnancies": 3, "Glucose": 170, "BMI": 36, "DiabetesPedigreeFunction": np.nan, "Age": 50}),
            (brfss_lr, {"HighBP": 1, "HighChol": 0, "BMI": 31, "Stroke": 0, "HeartDiseaseorAttack": 0,
                        "PhysActivity": 0, "Fruits": 1, "Veggies": 1, "GenHlth": 4, "DiffWalk": 0, "Sex": 1,
                        "Age": 8})]
    for f, row in rows:
        p = f.predict(row)
        ex = models.explain(f, row)
        base = models.average_person_risk(f)
        logit = math.log(base / (1 - base)) + ex["contribution"].sum()
        assert abs(1 / (1 + math.exp(-logit)) - p) < 1e-9
    assert models.explain(*rows[0]).iloc[0]["feature"] == "Glucose"


def test_higher_glucose_means_higher_risk(pima_lr):
    row = {"Pregnancies": 1, "Glucose": 100, "BMI": 25, "DiabetesPedigreeFunction": 0.3, "Age": 30}
    sw = models.sweep(pima_lr, row, "Glucose", [80, 120, 160, 200])
    assert sw["risk"].is_monotonic_increasing


def test_risk_band():
    assert models.risk_band(0.05, 0.14) == "band_lower"
    assert models.risk_band(0.14, 0.14) == "band_average"
    assert models.risk_band(0.30, 0.14) == "band_higher"


def test_v1_replica():
    v1 = models.v1_replica()
    assert 0.7 < v1["shown"] < 0.85 and 0.7 < v1["unseen"] < 0.85


@pytest.mark.parametrize("key", models.MODEL_KEYS)
def test_lab_models_pima(key):
    f = models.fit("pima", key)
    assert 0.75 < f.metrics["auc"] < 0.9
    assert len(models.roc(f)) > 10 and models.calibration(f)["n"].sum() == 192
    imp = models.importance(f)
    assert set(imp["feature"]) == set(f.cols)


# ---------------------------------------------------------------- published scores
@pytest.mark.parametrize("kw,band", [
    ({"a1c": 5.6}, "normal"), ({"a1c": 5.7}, "prediabetes"), ({"a1c": 6.4}, "prediabetes"), ({"a1c": 6.5}, "diabetes"),
    ({"fpg": 99}, "normal"), ({"fpg": 100}, "prediabetes"), ({"fpg": 125}, "prediabetes"), ({"fpg": 126}, "diabetes"),
    ({"ogtt": 139}, "normal"), ({"ogtt": 140}, "prediabetes"), ({"ogtt": 199}, "prediabetes"), ({"ogtt": 200}, "diabetes"),
])
def test_ada_thresholds(kw, band):
    res = scores.classify_labs(**kw)
    assert list(res["tests"].values())[0]["band"] == band


def test_ada_overall_rules():
    assert scores.classify_labs()["overall"] == "none"
    assert scores.classify_labs(a1c=5.4, fpg=92)["overall"] == "normal"
    assert scores.classify_labs(a1c=6.0, fpg=92)["overall"] == "prediabetes"
    assert scores.classify_labs(a1c=6.8, fpg=110)["overall"] == "diabetes_unconfirmed"
    assert scores.classify_labs(a1c=6.8, fpg=130)["overall"] == "diabetes_consistent"
    assert scores.classify_labs(random_glucose=250)["overall"] == "diabetes_unconfirmed"
    assert scores.classify_labs(random_glucose=250, symptoms=True)["overall"] == "diabetes_consistent"
    assert scores.classify_labs(random_glucose=150, symptoms=True)["overall"] == "normal"
    assert scores.classify_labs(fpg=60)["flags"] == ["flag_low"]
    assert scores.classify_labs(random_glucose=320)["flags"] == ["flag_very_high"]


def test_units():
    assert abs(scores.mmol_to_mgdl(7.0) - 126.1) < 0.1
    assert abs(scores.mgdl_to_mmol(200) - 11.1) < 0.05
    assert round(scores.a1c_to_mmolmol(6.5)) == 48 and round(scores.a1c_to_mmolmol(5.7)) == 39


@pytest.mark.parametrize("age,pts", [(20, 0), (34, 0), (35, 20), (49, 20), (50, 30), (75, 30)])
def test_idrs_age(age, pts):
    assert scores.idrs_age_points(age) == pts


@pytest.mark.parametrize("waist,sex,pts", [(79, "female", 0), (80, "female", 10), (89.5, "female", 10),
                                           (90, "female", 20), (89, "male", 0), (90, "male", 10),
                                           (99.5, "male", 10), (100, "male", 20)])
def test_idrs_waist(waist, sex, pts):
    assert scores.idrs_waist_points(waist, sex) == pts


def test_idrs_totals_and_categories():
    assert scores.idrs(60, 110, "male", "none", "both")["total"] == 100
    assert scores.idrs(25, 70, "female", "both", "none") == {
        "parts": {"age": 0, "waist": 0, "activity": 0, "family": 0}, "total": 0, "category": "low"}
    r = scores.idrs(52, 95, "male", "one", "one")
    assert r["total"] == 70 and r["category"] == "high"
    totals = {scores.idrs(a, w, "female", act, fam)["total"]
              for a in (20, 40, 60) for w in (70, 85, 95) for act in scores.IDRS_ACTIVITY for fam in scores.IDRS_FAMILY}
    assert all(x % 10 == 0 for x in totals)
    assert scores.idrs(40, 70, "female", "both", "one")["category"] == "moderate"     # 30
    assert scores.idrs(40, 85, "female", "one", "none")["category"] == "moderate"     # 50
    assert scores.idrs(50, 85, "female", "one", "none")["category"] == "high"         # 60


def test_bmi():
    assert abs(scores.bmi(70, 175) - 22.86) < 0.01
    assert scores.bmi_band(24) == "bmi_normal" and scores.bmi_band(24, asian=True) == "bmi_over"
    assert scores.bmi_band(26, asian=True) == "bmi_obese" and scores.bmi_band(31) == "bmi_obese"
    assert scores.bmi_band(17) == "bmi_under"


# ---------------------------------------------------------------- reports
def _results(pima_lr, brfss_lr):
    prow = {"Pregnancies": 2, "Glucose": 165, "BMI": 33, "DiabetesPedigreeFunction": np.nan, "Age": 45}
    brow = {"HighBP": 1, "HighChol": 1, "BMI": 32, "Stroke": 0, "HeartDiseaseorAttack": 0, "PhysActivity": 0,
            "Fruits": 1, "Veggies": 1, "GenHlth": 3, "DiffWalk": 0, "Sex": 0, "Age": 7}
    out = {}
    for kind, f, row in (("pima", pima_lr, prow), ("brfss", brfss_lr, brow)):
        p = f.predict(row)
        ex = models.explain(f, row)
        out[kind] = {"risk": p, "base": f.base_rate, "band": models.risk_band(p, f.base_rate), "ogtt_band": "prediabetes",
                     "glucose": 165.0, "reasons": [(r.feature, float(r.value), float(r.contribution),
                                                    r.feature == "DiabetesPedigreeFunction") for r in ex.itertuples()],
                     "whatif": {"risk": p - 0.05}}
    r = scores.idrs(45, 92, "male", "one", "one")
    out["idrs"] = dict(r, age=45, sex="male", waist_cm=92, activity="one", family="one")
    labs = scores.classify_labs(a1c=6.7, fpg=131.0)
    out["labs"] = {"overall": labs["overall"], "flags": labs["flags"], "unit": "mmol", "symptoms": False,
                   "tests": labs["tests"]}
    return out


def test_reports(pima_lr, brfss_lr):
    res = _results(pima_lr, brfss_lr)
    for lang in ("en", "hi", "ur"):
        for kind in res:
            lines = report.summary_lines(kind, res[kind], lang)
            assert lines and all(isinstance(x, str) and x for x in lines)
    lines = report.summary_lines("labs", res["labs"], "en")
    assert any("7.3 mmol/L" in x for x in lines)
    pdf = report.pdf(res, "Test Person ʼ — ü")
    assert pdf[:4] == b"%PDF" and len(pdf) > 20000
    ur = report.html_report(res, "<b>x</b>", "ur").decode("utf-8")
    assert 'dir="rtl"' in ur and "&lt;b&gt;" in ur and "data:image/png;base64" in ur
    assert report.pdf({})[:4] == b"%PDF"


def test_answer_labels():
    assert labels.answer("HighBP", 1.0, "en", "brfss") == "High blood pressure: Yes"
    assert labels.answer("Age", 7.0, "en", "brfss") == "Age: 50-54"
    assert labels.answer("DiabetesPedigreeFunction", 0.3725, "en", "pima", True) == \
        "Diabetes pedigree score = 0.37 (typical value)"
    assert "हाँ" in labels.answer("Fruits", 1.0, "hi", "brfss")


# ---------------------------------------------------------------- translations
def test_translations_complete():
    for key, entry in i18n.S.items():
        assert set(entry) == {"en", "hi", "ur"}, key
        en_fields = set(re.findall(r"{(\w+)", entry["en"]))
        for lang in ("hi", "ur"):
            assert entry[lang].strip(), (key, lang)
            assert set(re.findall(r"{(\w+)", entry[lang])) == en_fields, (key, lang)


def test_every_used_key_exists():
    pattern = re.compile(r"""\bt\(\s*["']([a-z0-9_]+)["']""")
    used = set()
    for path in list((ROOT / "views").glob("*.py")) + list((ROOT / "core").glob("*.py")) + [ROOT / "diabetes_main.py"]:
        used |= set(pattern.findall(path.read_text(encoding="utf-8")))
    used |= {"f_" + c for c in data.PIMA_FEATURES + data.BRFSS_ALL}
    used |= {b for b in ("band_lower", "band_average", "band_higher")} | {b + "_desc" for b in
                                                                        ("band_lower", "band_average", "band_higher")}
    used |= {"ogtt_" + b for b in ("normal", "prediabetes", "diabetes")} | {"flag_low", "flag_very_high"}
    used |= {"bmi_" + b for b in ("calc", "direct", "under", "normal", "over", "obese")}
    used |= {"unit_" + u for u in ("mgdl", "mmol", "cm", "inch")} | {"sex_female", "sex_male"}
    used |= {f"genhlth_{i}" for i in range(1, 6)} | {f"edu_{i}" for i in range(1, 7)}
    yes_no = ["HighBP", "HighChol", "Stroke", "HeartDiseaseorAttack", "DiffWalk", "PhysActivity", "Fruits", "Veggies"]
    used |= {"q_" + c for c in yes_no} | {"qh_" + c for c in yes_no} | {"whatif_" + c for c in
                                                                        ("PhysActivity", "Fruits", "Veggies")}
    used |= {f"idrs_act_{k}" for k in scores.IDRS_ACTIVITY} | {f"idrs_fam_{k}" for k in scores.IDRS_FAMILY}
    for c in ("low", "moderate", "high"):
        used |= {f"idrs_cat_{c}", f"idrs_cat_short_{c}", f"idrs_advice_{c}"}
    used |= {f"idrs_part_{k}" for k in ("age", "waist", "activity", "family")} | {"idrs_tip_waist", "idrs_tip_activity"}
    used |= {f"test_{k}" for k in ("a1c", "fpg", "ogtt", "random")}
    used |= {f"band_{k}" for k in ("normal", "prediabetes", "diabetes", "not_diagnostic")}
    for o in ("normal", "prediabetes", "diabetes_unconfirmed", "diabetes_consistent"):
        used |= {f"labs_overall_{o}", f"labs_advice_{o}"}
    used |= {f"ds_{d}_short" for d in models.DATASETS} | {f"model_{k}" for k in models.MODEL_KEYS}
    used |= {f"ml_left_out_why_{d}" for d in models.DATASETS}
    used |= {f"sdg{g}_{s}" for g in (3, 4, 10, 17) for s in ("t", "how")}
    used |= {f"new_{i}" for i in range(1, 7)} | {f"safety_{i}" for i in range(1, 6)} | {f"source_{i}" for i in range(1, 7)}
    used |= {f"limit_{i}" for i in range(1, 6)} | {f"fixed_{i}" for i in range(1, 7)}
    used |= {f"wx_{k}" for k in ("clear", "partly", "cloudy", "fog", "drizzle", "rain", "snow", "showers", "thunder")}
    missing = sorted(k for k in used if k not in i18n.S and not k.endswith("_"))
    assert not missing, missing


def test_no_unused_translations():
    """Catch typos the other way round: every string is reachable from somewhere."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in list((ROOT / "views").glob("*.py")) +
                     list((ROOT / "core").glob("*.py")) + [ROOT / "diabetes_main.py", Path(__file__)])
    unused = [k for k in i18n.S if f'"{k}"' not in text and not any(
        k.startswith(p) for p in ("f_", "wx_", "genhlth_", "edu_", "sdg", "new_", "safety_", "source_", "limit_",
                                  "fixed_", "q_", "qh_", "whatif_", "idrs_", "test_", "band_", "labs_", "ds_",
                                  "model_", "ml_left_out_why_", "ogtt_", "flag_", "bmi_", "unit_", "sex_", "home_"))]
    assert not unused, unused
