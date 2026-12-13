"""Published scoring rules - no machine learning, no Streamlit.

ADA (American Diabetes Association) "Standards of Care in Diabetes", diagnosis section:
    A1C            normal < 5.7 %    prediabetes 5.7-6.4 %       diabetes >= 6.5 %
    fasting (FPG)  normal < 100      prediabetes 100-125 mg/dL   diabetes >= 126 mg/dL
    2-h OGTT       normal < 140      prediabetes 140-199 mg/dL   diabetes >= 200 mg/dL
    random glucose >= 200 mg/dL WITH classic symptoms of high blood sugar -> diabetes
    Without unequivocal high blood sugar, diagnosis needs two abnormal results (same sample or two samples).

IDRS (MDRF Indian Diabetes Risk Score, Mohan et al., J Assoc Physicians India 2005;53:759-63):
    age <35 = 0, 35-49 = 20, >=50 = 30
    waist  women <80 / men <90 cm = 0, women 80-89 / men 90-99 = 10, women >=90 / men >=100 = 20
    activity  regular exercise + strenuous work = 0, either one = 20, neither = 30
    family history  none = 0, one parent = 10, both parents = 20
    total <30 low, 30-50 moderate, >=60 high (max 100)
"""
from __future__ import annotations

MGDL_PER_MMOLL = 18.016          # glucose: mg/dL = mmol/L x 18.016

# ---------------------------------------------------------------- ADA
FPG_PRE, FPG_DM = 100.0, 126.0
OGTT_PRE, OGTT_DM = 140.0, 200.0
A1C_PRE, A1C_DM = 5.7, 6.5
RANDOM_DM = 200.0
LOW_GLUCOSE = 70.0               # below this: low blood sugar (hypoglycaemia alert level)
VERY_HIGH_GLUCOSE = 300.0        # very high - seek care soon, urgently with symptoms


def mmol_to_mgdl(x: float) -> float:
    return x * MGDL_PER_MMOLL


def mgdl_to_mmol(x: float) -> float:
    return x / MGDL_PER_MMOLL


def a1c_to_mmolmol(pct: float) -> float:
    """NGSP % -> IFCC mmol/mol."""
    return (pct - 2.15) * 10.929


def _band(value: float, pre: float, dm: float) -> str:
    if value >= dm:
        return "diabetes"
    if value >= pre:
        return "prediabetes"
    return "normal"


def classify_labs(a1c: float | None = None, fpg: float | None = None, ogtt: float | None = None,
                  random_glucose: float | None = None, symptoms: bool = False) -> dict:
    """Classify lab values (glucose in mg/dL) against ADA thresholds.

    Returns {"tests": {name: {"value", "band"}}, "overall": key, "flags": [keys]} where overall is one of
    none / normal / prediabetes / diabetes_unconfirmed / diabetes_consistent.
    """
    tests: dict[str, dict] = {}
    if a1c is not None:
        tests["a1c"] = {"value": a1c, "band": _band(a1c, A1C_PRE, A1C_DM)}
    if fpg is not None:
        tests["fpg"] = {"value": fpg, "band": _band(fpg, FPG_PRE, FPG_DM)}
    if ogtt is not None:
        tests["ogtt"] = {"value": ogtt, "band": _band(ogtt, OGTT_PRE, OGTT_DM)}
    if random_glucose is not None:
        tests["random"] = {"value": random_glucose,
                           "band": "diabetes" if random_glucose >= RANDOM_DM else "not_diagnostic"}

    flags: list[str] = []
    glucose_values = [v for v in (fpg, ogtt, random_glucose) if v is not None]
    if any(v < LOW_GLUCOSE for v in glucose_values):
        flags.append("flag_low")
    if any(v >= VERY_HIGH_GLUCOSE for v in glucose_values):
        flags.append("flag_very_high")

    if not tests:
        return {"tests": tests, "overall": "none", "flags": flags}

    dm = [k for k, v in tests.items() if v["band"] == "diabetes"]
    if "random" in dm and symptoms:
        overall = "diabetes_consistent"          # random >= 200 with classic symptoms is enough on its own
    elif len([k for k in dm if k != "random"]) >= 2:
        overall = "diabetes_consistent"          # two different abnormal tests
    elif dm:
        overall = "diabetes_unconfirmed"         # one abnormal result -> repeat to confirm
    elif any(v["band"] == "prediabetes" for v in tests.values()):
        overall = "prediabetes"
    else:
        overall = "normal"
    return {"tests": tests, "overall": overall, "flags": flags}


# ---------------------------------------------------------------- IDRS
IDRS_ACTIVITY = {"both": 0, "one": 20, "none": 30}
IDRS_FAMILY = {"none": 0, "one": 10, "both": 20}


def idrs_age_points(age: float) -> int:
    if age >= 50:
        return 30
    if age >= 35:
        return 20
    return 0


def idrs_waist_points(waist_cm: float, sex: str) -> int:
    lo, hi = (80, 90) if sex == "female" else (90, 100)
    if waist_cm >= hi:
        return 20
    if waist_cm >= lo:
        return 10
    return 0


def idrs(age: float, waist_cm: float, sex: str, activity: str, family: str) -> dict:
    parts = {
        "age": idrs_age_points(age),
        "waist": idrs_waist_points(waist_cm, sex),
        "activity": IDRS_ACTIVITY[activity],
        "family": IDRS_FAMILY[family],
    }
    total = sum(parts.values())
    category = "high" if total >= 60 else ("moderate" if total >= 30 else "low")
    return {"parts": parts, "total": total, "category": category}


# ---------------------------------------------------------------- BMI
def bmi(weight_kg: float, height_cm: float) -> float:
    h = height_cm / 100.0
    return weight_kg / (h * h)


def bmi_band(value: float, asian: bool = False) -> str:
    """WHO adult BMI bands (25 overweight, 30 obesity). asian=True uses the lower Asia-Pacific cut-offs that
    India's consensus guideline also uses (23 overweight, 25 obesity)."""
    if value < 18.5:
        return "bmi_under"
    if asian:
        if value < 23:
            return "bmi_normal"
        if value < 25:
            return "bmi_over"
        return "bmi_obese"
    if value < 25:
        return "bmi_normal"
    if value < 30:
        return "bmi_over"
    return "bmi_obese"
