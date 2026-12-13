"""Personal report: summary lines (any UI language), PDF (English) and HTML (UI language)."""
from __future__ import annotations

import base64
import html
import io
from datetime import datetime, timezone

from fpdf import FPDF

from . import labels, viz
from .branding import APP_NAME, APP_URL, APP_VERSION, BRAND, COMPANY, COMPANY_EMAIL, COMPANY_SITE, COMPANY_TAGLINE
from .i18n import RTL_LANGUAGES, translate

ORDER = [("pima", "nav_lab_check"), ("brfss", "nav_lifestyle"), ("idrs", "nav_idrs"), ("labs", "nav_lab_results")]
_REPLACE = {"—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...", "≈": "~", "→": "->",
            "•": "-", "×": "x", "≤": "<=", "≥": ">=", "⭐": "*", "−": "-"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def _glucose_text(mgdl: float, unit: str) -> str:
    from .scores import mgdl_to_mmol
    return f"{mgdl:.0f} mg/dL" if unit == "mgdl" else f"{mgdl_to_mmol(mgdl):.1f} mmol/L"


# ---------------------------------------------------------------- summary lines
def summary_lines(kind: str, r: dict, lang: str) -> list[str]:
    def t(k, **kw):
        if lang in RTL_LANGUAGES:      # keep "35%" etc. left-to-right inside Urdu sentences
            kw = {a: f"\u2066{b}\u2069" if any(c.isdigit() for c in str(b)) else b for a, b in kw.items()}
        return translate(k, lang, **kw)

    out: list[str] = []
    if kind in ("pima", "brfss"):
        out.append(t("rep_risk", risk=_pct(r["risk"]), avg=_pct(r["base"]), band=t(r["band"])))
        if kind == "pima":
            out.append(t("rep_ogtt", value=f"{r['glucose']:.0f}", band=t("band_" + r["ogtt_band"])))
        top = []
        for feature, value, contrib, unknown in r["reasons"][:3]:
            word = t("raises") if contrib > 0 else t("lowers")
            top.append(f"{labels.answer(feature, value, lang, kind, unknown)} ({word})")
        out.append(t("rep_top") + ": " + "; ".join(top))
        w = r["whatif"]
        if abs(w["risk"] - r["risk"]) >= 0.0005:
            out.append(t("rep_whatif", risk=_pct(w["risk"])))
    elif kind == "idrs":
        out.append(t("rep_idrs", total=r["total"], cat=t("idrs_cat_short_" + r["category"])))
        out.append(", ".join(f"{t('idrs_part_' + k)}: {v}" for k, v in r["parts"].items()))
    elif kind == "labs":
        out.append(t("labs_overall_label") + ": " + t("labs_overall_" + r["overall"]))
        for k, v in r["tests"].items():
            val = f"{v['value']:.1f}%" if k == "a1c" else _glucose_text(v["value"], r["unit"])
            out.append(f"{t('test_' + k)}: {val} — {t('band_' + v['band'])}")
        out.extend(t(f) for f in r["flags"])
    return out


def _chart(kind: str, r: dict) -> bytes | None:
    if kind not in ("pima", "brfss") or not r.get("reasons"):
        return None
    top = r["reasons"][:8]
    names = [labels.answer(f, v, "en", kind, u) for f, v, _, u in top]
    return viz.contributions_png(names, [c for _, _, c, _ in top], "What moved the estimate (vs. an average person)")


# ---------------------------------------------------------------- PDF (English)
def _l1(text) -> str:
    s = str(text)
    for a, b in _REPLACE.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


def _hex(c: str):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


class _PDF(FPDF):
    def header(self):
        self.set_fill_color(*_hex(BRAND["primary"]))
        self.rect(0, 0, self.w, 18, "F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.set_xy(10, 4)
        self.cell(0, 6, _l1(f"{APP_NAME}  |  Personal diabetes risk summary"))
        self.set_font("Helvetica", "", 8)
        self.set_xy(10, 10)
        self.cell(0, 5, _l1(f"{COMPANY} - {COMPANY_TAGLINE}"))
        self.set_text_color(20, 35, 31)
        self.set_y(24)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 7.5)
        self.set_text_color(91, 107, 122)
        self.cell(0, 5, _l1(f"{APP_NAME} v{APP_VERSION} by {COMPANY} | {COMPANY_SITE} | {COMPANY_EMAIL}"
                            f" | Page {self.page_no()}"), align="C")


def _section(pdf: _PDF, title: str):
    pdf.ln(2)
    pdf.set_text_color(*_hex(BRAND["primary"]))
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, _l1(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 35, 31)
    pdf.set_font("Helvetica", "", 9.5)


def _para(pdf: _PDF, text: str, size: float = 9.5, style: str = ""):
    pdf.set_font("Helvetica", style, size)
    pdf.multi_cell(0, 5, _l1(text), new_x="LMARGIN", new_y="NEXT")


def _image(pdf: _PDF, png: bytes, w: float):
    from PIL import Image
    iw, ih = Image.open(io.BytesIO(png)).size
    h = w * ih / iw
    if pdf.get_y() + h > pdf.h - 16:
        pdf.add_page()
    pdf.image(io.BytesIO(png), x=(pdf.w - w) / 2, w=w)
    pdf.ln(2)


def pdf(results: dict, name: str = "") -> bytes:
    def t(k, **kw):
        return translate(k, "en", **kw)

    doc = _PDF(format="A4")
    doc.set_auto_page_break(True, margin=16)
    doc.add_page()
    _para(doc, f"Generated {_now()}" + (f"  |  Prepared for: {name.strip()}" if name and name.strip() else ""), 9)
    doc.set_fill_color(255, 248, 236)
    doc.set_draw_color(246, 217, 168)
    doc.set_font("Helvetica", "B", 9)
    doc.multi_cell(0, 5, _l1(t("safety_long")), border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    n = 0
    for kind, title in ORDER:
        r = results.get(kind)
        if not r:
            continue
        n += 1
        _section(doc, f"{n}. {t(title)}")
        for line in summary_lines(kind, r, "en"):
            _para(doc, "- " + line)
        png = _chart(kind, r)
        if png:
            _image(doc, png, 150)
    _section(doc, f"{n + 1}. What to do next")
    _para(doc, t("rep_next"))
    _section(doc, f"{n + 2}. Sources and limits")
    for i in range(1, 5):
        _para(doc, "- " + t(f"source_{i}"), 8.5)
    _para(doc, t("rep_limits"), 8.5, "I")
    _para(doc, f"Made with {APP_NAME}: {APP_URL}", 8)
    return bytes(doc.output())


# ---------------------------------------------------------------- HTML (UI language)
def _img(png: bytes) -> str:
    return f'<img style="max-width:100%;height:auto" alt="" src="data:image/png;base64,{base64.b64encode(png).decode()}"/>'


def html_report(results: dict, name: str, lang: str) -> bytes:
    def t(k, **kw):
        return translate(k, lang, **kw)

    rtl = lang in RTL_LANGUAGES
    b = BRAND
    parts = []
    for kind, title in ORDER:
        r = results.get(kind)
        if not r:
            continue
        lines = "".join(f"<li>{html.escape(x)}</li>" for x in summary_lines(kind, r, lang))
        png = _chart(kind, r)
        parts.append(f"<h2>{html.escape(t(title))}</h2><ul>{lines}</ul>{_img(png) if png else ''}")
    sources = "".join(f"<li>{html.escape(t(f'source_{i}'))}</li>" for i in range(1, 5))
    who = f"<p><b>{html.escape(t('report_name'))}:</b> {html.escape(name.strip())}</p>" if name and name.strip() else ""
    body = (f"{who}<div class='safe'>⚕️ {html.escape(t('safety_long'))}</div>{''.join(parts)}"
            f"<h2>{html.escape(t('rep_next_t'))}</h2><p>{html.escape(t('rep_next'))}</p>"
            f"<h2>{html.escape(t('sources_title'))}</h2><ul class='note'>{sources}</ul>"
            f"<p class='note'>{html.escape(t('rep_limits'))}</p>")
    title = f"{APP_NAME} — {t('report_title')}"
    doc = f"""<!DOCTYPE html><html lang="{lang}" dir="{'rtl' if rtl else 'ltr'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<style>
body{{font-family:{"'Noto Nastaliq Urdu'," if rtl else ""}'Segoe UI','Noto Sans','Noto Sans Devanagari',sans-serif;margin:0;background:{b['bg']};color:{b['ink']};line-height:{1.9 if rtl else 1.5}}}
header{{background:{b['primary']};color:#fff;padding:18px 28px}} header h1{{margin:0;font-size:22px}} header p{{margin:4px 0 0;opacity:.85}}
main{{max-width:900px;margin:0 auto;padding:20px 24px}} h2{{color:{b['primary']};border-bottom:2px solid {b['accent']};padding-bottom:4px}}
.safe{{background:#FFF8EC;border:1px solid #F6D9A8;border-radius:10px;padding:10px 14px;color:#5a3d00}}
.note{{color:{b['muted']};font-size:13px}} footer{{text-align:center;color:{b['muted']};font-size:13px;padding:20px}}
img{{background:#fff;border:1px solid {b['border']};border-radius:8px}}
@media print{{header{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style></head><body>
<header><h1>{html.escape(title)}</h1><p>{COMPANY} — {COMPANY_TAGLINE} · {_now()}</p></header>
<main>{body}</main>
<footer>{APP_NAME} v{APP_VERSION} · <a href="{COMPANY_SITE}">{COMPANY}</a> · {COMPANY_EMAIL}</footer>
</body></html>"""
    return doc.encode("utf-8")
