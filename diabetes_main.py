"""DiaRisk - free diabetes risk checks by Ibtidaa Tech.

Entry point for Streamlit (file name kept so the existing deployment and its URL keep working):
    streamlit run diabetes_main.py
"""
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="DiaRisk · Ibtidaa Tech",
    page_icon="🩸",
    layout="wide",
    initial_sidebar_state="auto",
    menu_items={
        "About": "DiaRisk by Ibtidaa Tech — From Beginning to Impact. Educational screening tool, not a diagnosis. "
                 "https://ibtidaatech.com",
        "Report a bug": "mailto:ibtidaatech@gmail.com",
    },
)

from core import branding, ui  # noqa: E402  (after set_page_config)

LOGO = Path(__file__).resolve().parent / "assets" / "logo.png"
if LOGO.exists():
    st.logo(str(LOGO), link=branding.COMPANY_SITE, size="large")

ui.inject_css()

t = ui.t
pages = {
    t("nav_group_checks"): [
        st.Page("views/home.py", title=t("nav_home"), icon="🏠", url_path="home", default=True),
        st.Page("views/lab_check.py", title=t("nav_lab_check"), icon="🧪", url_path="lab_check"),
        st.Page("views/lifestyle_check.py", title=t("nav_lifestyle"), icon="🏃", url_path="lifestyle_check"),
        st.Page("views/idrs.py", title=t("nav_idrs"), icon="🇮🇳", url_path="idrs"),
        st.Page("views/lab_results.py", title=t("nav_lab_results"), icon="📋", url_path="lab_results"),
        st.Page("views/report.py", title=t("nav_report"), icon="📝", url_path="report"),
    ],
    t("nav_group_learn"): [
        st.Page("views/explorer.py", title=t("nav_explorer"), icon="📊", url_path="explorer"),
        st.Page("views/model_lab.py", title=t("nav_model_lab"), icon="🔬", url_path="model_lab"),
        st.Page("views/about.py", title=t("nav_about"), icon="ℹ️", url_path="about"),
    ],
}
nav = st.navigation(pages, position="sidebar")

ui.sidebar_controls()
st.sidebar.divider()
st.sidebar.markdown(f"**🌦️ {t('weather_title')}**")
card_slot = st.sidebar.container()          # drawn after the controls so it never lags a click
location_box = st.sidebar.expander("📍 " + t("location"), expanded=False)
ui.location_controls(location_box)
with card_slot:
    ui.weather_card(full=False)

ui.header()
nav.run()
ui.footer()
