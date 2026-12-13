# DiaRisk: free diabetes risk checks

**DiaRisk** by [Ibtidaa Tech](https://ibtidaatech.com) (*From Beginning to Impact*) is version 2 of the *Early Diabetes Prediction* app. It is an educational screening tool in **English, Hindi and Urdu**. It is not a diagnosis.

Live app: https://khurramrashid6893-diabetes-project102-diabetes-main-9pta33.streamlit.app/

![Home](assets/screenshots/home.jpg)

## Four checks

| Check | What you need | How it works |
|---|---|---|
| 🧪 **Lab-based check** | a 2-hour glucose (OGTT) result | Logistic regression trained on the Pima Indians Diabetes Database (768 women). Values recorded as 0 ("not measured") are treated as missing. |
| 🏃 **Lifestyle check** | height, weight, 12 questions | Logistic regression trained on the CDC BRFSS 2015 survey (253,680 US adults). No blood test needed. |
| 🇮🇳 **Indian Diabetes Risk Score** | a measuring tape | The published MDRF-IDRS (Mohan et al., 2005): age, waist, activity and family history, scored out of 100. |
| 📋 **Lab result checker** | HbA1c / fasting / OGTT / random glucose | Compares your results with the ADA diagnostic thresholds and applies the two-test confirmation rule. |

Each model check also shows:

- **why** it gave that estimate: each answer's exact push on the log-odds, compared with an average person;
- **what-if** sliders.

**My report** collects your results into a PDF (English) or HTML file (in your chosen language). **Data explorer** and **Model lab** compare 4 models on held-out data and include:

- ROC curves, confusion matrix, threshold slider and calibration;
- permutation importance, the decision-tree drawing and odds ratios.

The app also shows live local time and weather (Open-Meteo, GPS or city search).

![Lab-based check](assets/screenshots/lab_check.jpg)

## What was fixed from v1

1. **Old commands.** v1 used Streamlit 0.83 commands that no longer exist (`beta_columns`, `beta_expander`, `plot_confusion_matrix`). Its requirements also pinned `streamlit==0.83` while the code called `st.cache_data`.
2. **Misleading accuracy.** v1 showed accuracy measured on its own training data, and labelled a cross-validated ROC AUC as "accuracy". v2 reports held-out test metrics plus 5-fold CV.
3. **Zeros used as real values.** 652 "not measured" zeros (insulin 0, BMI 0, and so on) were used as real values. They are now treated as missing.
4. **Impossible inputs.** Sliders allowed blood pressure up to 400 and BMI 0, and the pedigree score accepted whole numbers only. v2 uses realistic ranges and "I don't know" options.
5. **Unsafe wording.** v1 told people they were "free from diabetes". v2 gives an estimate, compares it with the average and adds a safety note on every page.
6. **Old hosting files.** The Heroku `Procfile` and `setup.sh` are removed.

### Safety choices in the models

- **Lifestyle check.** It leaves out smoking, heavy drinking and days of poor health. In this one-time survey their links run backwards: people change their habits after a diagnosis, so a model would learn that heavy drinking "lowers" risk.
- **Lab-based check.** It leaves out blood pressure, skin-fold and insulin. They added nothing once the other measurements were known.
- **Tests.** A test fails if any known risk factor ever gets a risk-lowering weight.

![Model lab](assets/screenshots/model_lab.jpg)

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run diabetes_main.py
```

Tests (99 checks: every page in all 3 languages, user flows, scoring rules, reports and translations):

```bash
pip install -r requirements-dev.txt
pytest -q
```

Tested with Python 3.11, 3.12 and 3.13, using both the oldest allowed versions (Streamlit 1.44, scikit-learn 1.5, pandas 2.2.2) and the newest.

## Project layout

```
diabetes_main.py        entry point (same name as v1, so the deployed URL keeps working)
core/                   data, models, scores (ADA, IDRS, BMI), labels, report, viz, i18n, ui, weather, branding
views/                  home, lab_check, lifestyle_check, idrs, lab_results, report, explorer, model_lab, about
data/pima/diabetes.csv  Pima Indians Diabetes Database (moved from diabetes-file.csv)
data/brfss/             CDC BRFSS 2015 diabetes health indicators (gzip, 1.7 MB)
tests/                  pytest + Streamlit AppTest
```

![Urdu](assets/screenshots/urdu.jpg)

## Sources

- Pima Indians Diabetes Database: US National Institute of Diabetes and Digestive and Kidney Diseases; Smith JW et al., 1988; UCI Machine Learning Repository.
- CDC Behavioral Risk Factor Surveillance System 2015 (public domain), as cleaned by Alex Teboul (Kaggle, "Diabetes Health Indicators").
- American Diabetes Association, *Standards of Care in Diabetes*, Section 2: Diagnosis and Classification.
- Mohan V et al. A simplified Indian Diabetes Risk Score for screening for undiagnosed diabetic subjects. *J Assoc Physicians India* 2005;53:759-63.

## SDGs

- **SDG 3**, Good Health and Well-being (target 3.4, non-communicable diseases): the core goal.
- **SDG 10**, Reduced Inequalities: the app is free, needs no sign-up, offers 3 languages and an India-specific score.
- **SDG 4**, Quality Education: the model lab and data explorer.
- **SDG 17**, Partnerships for the Goals: open data and open source.

## Privacy

There are no accounts and no database. Your answers stay in your browser session. The weather card sends only your chosen city or GPS location to Open-Meteo.

---
Developer: Khurram Rashid · ibtidaatech@gmail.com · © Ibtidaa Tech
