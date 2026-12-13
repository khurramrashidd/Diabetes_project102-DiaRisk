"""Human-readable labels for model answers in any UI language (used by the pages and the reports)."""
from __future__ import annotations

from . import data
from .i18n import translate


def fmt_value(feature: str, v) -> str:
    if v is None or (isinstance(v, float) and v != v):
        return "–"
    if feature == "DiabetesPedigreeFunction":
        return f"{v:.2f}"
    if feature == "BMI":
        return f"{v:.1f}"
    return f"{v:.0f}"


def answer(feature: str, value, lang: str, dataset: str, unknown: bool = False) -> str:
    """e.g. 'High blood pressure: Yes', 'Age: 45-49', 'Glucose = 150 (typical value)'."""
    def t(k, **kw):
        return translate(k, lang, **kw)

    name = t("f_" + feature)
    if dataset == "brfss":
        if feature in data.BRFSS_BINARY:
            return f"{name}: {t('yes') if value >= 0.5 else t('no')}"
        if feature == "Age":
            return f"{name}: {data.BRFSS_AGE[int(value)]}"
        if feature == "Sex":
            return f"{name}: {t('sex_male') if value >= 0.5 else t('sex_female')}"
        if feature == "GenHlth":
            return f"{name}: {t('genhlth_' + str(int(value)))}"
    text = f"{name} = {fmt_value(feature, value)}"
    if unknown:
        text += f" ({t('typical_short')})"
    return text
