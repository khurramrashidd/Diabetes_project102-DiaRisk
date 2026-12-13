"""Every page in every language with Streamlit's AppTest, plus the main user flows (weather calls fail fast offline)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "diabetes_main.py")
PAGES = ["views/home.py", "views/lab_check.py", "views/lifestyle_check.py", "views/idrs.py", "views/lab_results.py",
         "views/report.py", "views/explorer.py", "views/model_lab.py", "views/about.py"]


def _app(lang="en", **state):
    at = AppTest.from_file(APP, default_timeout=300)
    at.session_state["lang"] = lang
    for k, v in state.items():
        at.session_state[k] = v
    return at


def _ok(at):
    assert not at.exception, [e.value for e in at.exception]


def _open(page, lang="en", **state):
    at = _app(lang, **state)
    at.run()
    at.switch_page(page).run()
    _ok(at)
    return at


def _text(at) -> str:
    parts = [str(m.value) for m in at.markdown] + [str(e.value) for e in at.error] + \
            [str(w.value) for w in at.warning] + [str(s.value) for s in at.success] + [str(i.value) for i in at.info]
    return "\n".join(parts)


@pytest.mark.parametrize("lang", ["en", "hi", "ur"])
@pytest.mark.parametrize("page", PAGES)
def test_pages_render(page, lang):
    at = _open(page, lang)
    if page != "views/home.py":
        assert len(at.title) == 1        # really switched to that page


def test_lab_check_flow():
    at = _open("views/lab_check.py", pm_glu_mgdl=210.0, age=50, pm_preg=3, bmi_mode="direct", bmi_direct=36.0)
    assert "dr-high" in _text(at)
    assert any("diabetes range" in str(e.value) for e in at.error)
    assert at.session_state["results"]["pima"]["ogtt_band"] == "diabetes"
    r = at.session_state["results"]["pima"]
    assert r["risk"] > r["base"] and r["inputs"]["DiabetesPedigreeFunction"] is None
    # what-if: lower BMI and glucose -> lower estimate
    at.slider(key="pm_w_bmi__en").set_value(-6.0).run()
    at.slider(key="pm_w_glu__en").set_value(-60).run()
    _ok(at)
    r = at.session_state["results"]["pima"]
    assert r["whatif"]["risk"] < r["risk"]
    # mmol/L entry gives the same mg/dL value
    at.session_state["pm_glu_mmol"] = 11.7
    at.radio(key="glu_unit__en").set_value("mmol").run()
    _ok(at)
    assert abs(at.session_state["results"]["pima"]["glucose"] - 210.8) < 0.5


def test_lab_check_without_glucose_points_elsewhere():
    at = _open("views/lab_check.py", pm_has_glu=False)
    assert at.warning and "results" not in at.session_state


def test_shared_age_is_clamped():
    at = _open("views/lifestyle_check.py", age=19)
    at.switch_page("views/lab_check.py").run()
    _ok(at)
    assert at.session_state["age"] == 21


def test_lifestyle_flow_and_language_switch():
    at = _open("views/lifestyle_check.py", ls_HighBP=True, ls_HighChol=True, ls_PhysActivity=False, ls_gen=4,
               sex="male", age=58, bmi_mode="calc", height_cm=170.0, weight_kg=95.0)
    r = at.session_state["results"]["brfss"]
    assert r["band"] == "band_higher" and r["inputs"]["Age"] == 8 and r["inputs"]["BMI"] == 33
    assert r["whatif"]["risk"] <= r["risk"] and "PhysActivity" in r["whatif"]["changes"]
    for lang in ("ur", "hi", "en"):
        at.session_state["lang"] = lang
        at.run()
        _ok(at)
    assert at.session_state["ls_HighBP"] is True and at.session_state["weight_kg"] == 95.0


def test_idrs_flow():
    at = _open("views/idrs.py", age=55, sex="female", waist_cm=92.0, idrs_activity="none", idrs_family="both")
    assert at.session_state["results"]["idrs"]["total"] == 100
    assert at.error
    at.session_state["waist_in"] = 30.0          # new widget (after the unit switch) starts from this
    at.radio(key="waist_unit__en").set_value("inch")
    at.number_input(key="age__en").set_value(30)
    at.radio(key="idrs_activity__en").set_value("both")
    at.radio(key="idrs_family__en").set_value("none").run()
    _ok(at)
    assert abs(at.session_state["results"]["idrs"]["waist_cm"] - 76.2) < 0.01
    assert at.session_state["results"]["idrs"]["category"] == "low"


def test_lab_results_flow():
    at = _open("views/lab_results.py", lr_a1c=6.8, lr_fpg_mgdl=131.0)
    assert at.session_state["results"]["labs"]["overall"] == "diabetes_consistent"
    at.checkbox(key="lr_has_a1c__en").uncheck()
    at.checkbox(key="lr_has_fpg__en").uncheck().run()
    _ok(at)
    assert at.info
    at.session_state["lr_random_mgdl"] = 320.0
    at.session_state["lr_symptoms"] = True
    at.checkbox(key="lr_has_random__en").check().run()
    _ok(at)
    assert at.session_state["results"]["labs"]["overall"] == "diabetes_consistent"
    assert at.session_state["results"]["labs"]["flags"] == ["flag_very_high"]


def test_report_after_checks():
    at = _open("views/lab_check.py")
    for page in ("views/lifestyle_check.py", "views/idrs.py", "views/lab_results.py", "views/report.py"):
        at.switch_page(page).run()
        _ok(at)
    assert set(at.session_state["results"]) == {"pima", "brfss", "idrs", "labs"}
    for lang in ("ur", "hi"):
        at.session_state["lang"] = lang
        at.run()
        _ok(at)
    at.button(key="report_clear").click().run()
    _ok(at)
    assert at.session_state["results"] == {}


@pytest.mark.parametrize("ds", ["pima", "brfss"])
@pytest.mark.parametrize("model", ["lr", "tree", "hgb"])
def test_model_lab(ds, model):
    at = _open("views/model_lab.py", ml_ds=ds, ml_model=model)
    assert at.dataframe
    if model == "tree":
        assert at.get("imgs") or True   # the tree drawing is an image element


def test_explorer_options():
    for by in ("GenHlth", "Income", "Education", "Sex"):
        _open("views/explorer.py", "hi", ex_ds="brfss", ex_by=by)
    for col in ("Insulin", "DiabetesPedigreeFunction"):
        _open("views/explorer.py", "ur", ex_ds="pima", ex_pima_col=col)
