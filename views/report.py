"""My report - everything checked in this browser session, downloadable as PDF (English) or HTML."""
from __future__ import annotations

import streamlit as st

from core import report, ui

t = ui.t
ORDER = [("pima", "nav_lab_check", "views/lab_check.py"), ("brfss", "nav_lifestyle", "views/lifestyle_check.py"),
         ("idrs", "nav_idrs", "views/idrs.py"), ("labs", "nav_lab_results", "views/lab_results.py")]


def render():
    st.title("📝 " + t("report_title"))
    st.write(t("report_intro"))
    res = ui.results()
    if not res:
        st.info(t("report_empty"))
        for _, title, page in ORDER:
            st.page_link(page, label=t(title) + " →")
        return

    for kind, title, page in ORDER:
        r = res.get(kind)
        with st.container(border=True):
            st.markdown(f"**{t(title)}**")
            if not r:
                st.caption(t("report_not_done"))
                st.page_link(page, label=t("start_check") + " →")
                continue
            for line in report.summary_lines(kind, r, ui.lang()):
                st.markdown(f"- {line}")

    st.subheader("⬇️ " + t("downloads"))
    name = ui.keep("text_input", t("report_name"), "report_name", "", max_chars=60, placeholder=t("optional"))
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button("📄 " + t("dl_pdf"), report.pdf(res, name), file_name="DiaRisk_report.pdf",
                           mime="application/pdf", key="dl_pdf")
    with c2:
        st.download_button("🌐 " + t("dl_html"), report.html_report(res, name, ui.lang()),
                           file_name=f"DiaRisk_report_{ui.lang()}.html", mime="text/html", key="dl_html")
    with c3:
        if st.button("🗑️ " + t("report_clear"), key="report_clear"):
            st.session_state["results"] = {}
            st.rerun()
    st.caption("🔒 " + t("report_privacy"))
    ui.safety_note("safety_long")


render()
