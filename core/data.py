"""The two bundled datasets. No Streamlit imports (tested on their own).

Pima  - 768 women aged 21+ of Pima heritage (Arizona, USA) with lab measurements. In the original file a 0
        in Glucose, BloodPressure, SkinThickness, Insulin or BMI means "not measured"; v1 of this app
        trained on those zeros as if they were real values. Here they become missing (NaN).
BRFSS - CDC Behavioral Risk Factor Surveillance System 2015, 253,680 US adults, self-reported answers.
        Outcome = told by a doctor they have diabetes (prediabetes and diabetes only during pregnancy
        are counted as "no").
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
PIMA_FILE = DATA / "pima" / "diabetes.csv"
BRFSS_FILE = DATA / "brfss" / "diabetes_brfss2015.csv.gz"

TARGET = "Outcome"

# ---------------------------------------------------------------- Pima
PIMA_FEATURES = ["Pregnancies", "Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI",
                 "DiabetesPedigreeFunction", "Age"]
# The risk check uses 5 of the 8 measurements: blood pressure, skin-fold and insulin add nothing once these
# are known (same test ROC AUC), most people do not know their skin-fold or 2-hour insulin, and their small
# negative weights would wrongly tell people that higher blood pressure lowers risk.
PIMA_RISK = ["Pregnancies", "Glucose", "BMI", "DiabetesPedigreeFunction", "Age"]
PIMA_ZERO_IS_MISSING = ["Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI"]
PIMA_UNITS = {"Glucose": "mg/dL", "BloodPressure": "mm Hg", "SkinThickness": "mm", "Insulin": "µU/mL",
              "BMI": "kg/m²", "Age": "years"}

# ---------------------------------------------------------------- BRFSS
BRFSS_ALL = ["HighBP", "HighChol", "CholCheck", "BMI", "Smoker", "Stroke", "HeartDiseaseorAttack",
             "PhysActivity", "Fruits", "Veggies", "HvyAlcoholConsump", "AnyHealthcare", "NoDocbcCost",
             "GenHlth", "MentHlth", "PhysHlth", "DiffWalk", "Sex", "Age", "Education", "Income"]
# The risk check uses 12 of the 21 answers (the model lab shows this costs very little accuracy):
# - income, education, US health-insurance access and "cholesterol checked in 5 years" describe the US
#   health system more than the person;
# - smoking, heavy drinking and days of poor physical / mental health are left out because in this one-time
#   survey their link runs backwards (people who already know they have diabetes drink less, for example),
#   so a model would wrongly "learn" that heavy drinking lowers risk. The tool must never suggest that.
BRFSS_FEATURES = ["HighBP", "HighChol", "BMI", "Stroke", "HeartDiseaseorAttack", "PhysActivity", "Fruits",
                  "Veggies", "GenHlth", "DiffWalk", "Sex", "Age"]
BRFSS_LEFT_OUT = [c for c in BRFSS_ALL if c not in BRFSS_FEATURES]
BRFSS_BINARY = ["HighBP", "HighChol", "Smoker", "Stroke", "HeartDiseaseorAttack", "PhysActivity", "Fruits",
                "Veggies", "HvyAlcoholConsump", "DiffWalk", "CholCheck", "AnyHealthcare", "NoDocbcCost"]

# BRFSS age code -> label (5-year bands)
BRFSS_AGE = {1: "18-24", 2: "25-29", 3: "30-34", 4: "35-39", 5: "40-44", 6: "45-49", 7: "50-54",
             8: "55-59", 9: "60-64", 10: "65-69", 11: "70-74", 12: "75-79", 13: "80+"}
BRFSS_AGE_LOW = {1: 18, 2: 25, 3: 30, 4: 35, 5: 40, 6: 45, 7: 50, 8: 55, 9: 60, 10: 65, 11: 70, 12: 75, 13: 80}
BRFSS_INCOME = {1: "< $10k", 2: "$10-15k", 3: "$15-20k", 4: "$20-25k", 5: "$25-35k", 6: "$35-50k",
                7: "$50-75k", 8: "≥ $75k"}


def age_to_code(age: float) -> int:
    """Age in years -> BRFSS 5-year age code (1..13)."""
    code = 1
    for c, low in BRFSS_AGE_LOW.items():
        if age >= low:
            code = c
    return code


def load_pima(raw: bool = False) -> pd.DataFrame:
    df = pd.read_csv(PIMA_FILE)
    missing = [c for c in PIMA_FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"Pima file is missing columns: {missing}")
    df = df[PIMA_FEATURES + [TARGET]].astype(float)
    if not raw:
        for c in PIMA_ZERO_IS_MISSING:
            df.loc[df[c] == 0, c] = np.nan
    df[TARGET] = df[TARGET].astype(int)
    return df


def load_brfss() -> pd.DataFrame:
    df = pd.read_csv(BRFSS_FILE, dtype="int16")
    df = df.rename(columns={"Diabetes_binary": TARGET})
    missing = [c for c in BRFSS_ALL + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"BRFSS file is missing columns: {missing}")
    return df[BRFSS_ALL + [TARGET]]


def missing_zero_counts(raw: pd.DataFrame) -> pd.Series:
    """How many zeros the original Pima file has in columns where 0 is impossible."""
    return (raw[PIMA_ZERO_IS_MISSING] == 0).sum()


def pima_typical() -> dict:
    """Median of each Pima feature (used when the person does not know a value)."""
    return load_pima()[PIMA_FEATURES].median().to_dict()
