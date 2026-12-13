import html

import streamlit as st

from core import branding, ui

t = ui.t

CHECKS = [
    ("views/lab_check.py", "🧪", "home_lab_t", "home_lab_b", "home_lab_need"),
    ("views/lifestyle_check.py", "🏃", "home_life_t", "home_life_b", "home_life_need"),
    ("views/idrs.py", "🇮🇳", "home_idrs_t", "home_idrs_b", "home_idrs_need"),
    ("views/lab_results.py", "📋", "home_labs_t", "home_labs_b", "home_labs_need"),
]


def render():
    st.markdown(
        f"""<div class="as-hero"><h1>{html.escape(t('home_hero_title'))}</h1>
        <p>{html.escape(t('home_hero_body'))}</p>
        <div style="margin-top:14px">{ui.sdg_badges(branding.CORE_SDGS + branding.SUPPORTING_SDGS)}</div>
        </div>""",
        unsafe_allow_html=True,
    )
    ui.safety_note("safety_long")

    st.subheader("🧭 " + t("home_which"))
    cols = st.columns(4)
    for col, (page, icon, title, body, need) in zip(cols, CHECKS):
        with col:
            st.markdown(ui.card(f"{icon} {t(title)}", t(body)), unsafe_allow_html=True)
            st.caption("🧾 " + t(need))
            st.page_link(page, label=t("start_check") + " →")

    st.write("")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("📚 " + t("home_data_title"))
        p, b = ui.pima(), ui.brfss()
        ui.stat_cards([
            (t("ds_pima_short"), f"{len(p):,}", t("people")),
            (t("ds_brfss_short"), f"{len(b):,}", t("people")),
            (t("with_diabetes_pima"), ui.pct(p['Outcome'].mean()), "Pima"),
            (t("with_diabetes_brfss"), ui.pct(b['Outcome'].mean(), 1), "CDC 2015"),
        ])
        st.caption(t("home_data_note"))
        st.subheader("✨ " + t("whats_new"))
        st.markdown("\n".join(f"- {t(f'new_{i}')}" for i in range(1, 7)))
        st.page_link("views/explorer.py", label=t("nav_explorer") + " →")
        st.page_link("views/model_lab.py", label=t("nav_model_lab") + " →")
    with right:
        st.subheader("🌦️ " + t("weather_title"))
        ui.weather_card(full=True)
        st.caption("💧 " + t("weather_health_tip"))


render()
