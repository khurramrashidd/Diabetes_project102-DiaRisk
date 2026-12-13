"""Streamlit glue: language, cached data/models, saved results, sidebar, header/footer, weather card."""
from __future__ import annotations

import html
import json
from datetime import datetime
from typing import Optional

import streamlit as st
import streamlit.components.v1 as components

from . import branding, data, i18n, models, scores, weather

try:  # browser geolocation (optional - app still works with city search if missing)
    from streamlit_js_eval import get_geolocation
except Exception:  # pragma: no cover
    get_geolocation = None


def html_frame(doc: str, height: int) -> None:
    """Render a self-contained HTML document in an iframe.

    Newer Streamlit replaces st.components.v1.html with st.iframe; older versions only have the former.
    """
    if hasattr(st, "iframe"):
        st.iframe(doc, height=height)
    else:  # older Streamlit
        components.html(doc, height=height)


# ---------------------------------------------------------------- language
def lang() -> str:
    value = st.session_state.get("lang", "en")
    return value if value in i18n.LANGUAGES else "en"


def t(key: str, **kwargs) -> str:
    if kwargs and is_rtl():   # keep numbers like "35%" or "0.82" left-to-right inside Urdu sentences
        kwargs = {k: f"\u2066{v}\u2069" if any(ch.isdigit() for ch in str(v)) else v for k, v in kwargs.items()}
    return i18n.translate(key, lang(), **kwargs)


def is_rtl() -> bool:
    return lang() in i18n.RTL_LANGUAGES


# ---------------------------------------------------------------- language-safe choice widgets
def choice(kind: str, label: str, options: list, key: str, format_func=str, default=None, container=None, **kw):
    """Selectbox / radio / multiselect whose labels are translated.

    The chosen value is kept under `key` (plain session state, survives language switches), while the
    widget itself gets a per-language key so translated labels never clash with an old selection.
    """
    box = container if container is not None else st
    labels = {o: format_func(o) for o in options}      # fixed now, in the current language
    format_func = labels.__getitem__
    if kind == "multiselect":
        current = [v for v in st.session_state.get(key, default if default is not None else []) if v in options]
        value = box.multiselect(label, options, default=current, format_func=format_func,
                                key=f"{key}__{lang()}", **kw)
    else:
        current = st.session_state.get(key, default if default is not None else options[0])
        index = options.index(current) if current in options else 0
        fn = box.radio if kind == "radio" else box.selectbox
        value = fn(label, options, index=index, format_func=format_func, key=f"{key}__{lang()}", **kw)
    st.session_state[key] = value
    return value


# ---------------------------------------------------------------- generic widgets that survive language switches
def keep(kind: str, label: str, key: str, default, container=None, **kw):
    """number_input / slider / toggle / checkbox whose value is kept under `key` across language switches."""
    box = container if container is not None else st
    value = st.session_state.get(key, default)
    out = getattr(box, kind)(label, value=value, key=f"{key}__{lang()}", **kw)
    st.session_state[key] = out
    return out


def num(label: str, key: str, default, lo, hi, step, container=None, **kw):
    """Number input shared between pages (e.g. age): the stored value is clamped into this page's range."""
    cast = float if isinstance(step, float) else int
    v = st.session_state.get(key, default)
    try:
        v = cast(min(max(cast(v), cast(lo)), cast(hi)))
    except (TypeError, ValueError):
        v = cast(default)
    st.session_state[key] = v
    return keep("number_input", label, key, v, container=container, min_value=cast(lo), max_value=cast(hi),
                step=cast(step), **kw)


def bmi_input(container=None) -> float:
    """Height + weight (or BMI directly). Shared keys so every page remembers the same body measures."""
    box = container if container is not None else st
    mode = choice("radio", t("bmi_how"), ["calc", "direct"], "bmi_mode", format_func=lambda k: t("bmi_" + k),
                  container=box, horizontal=True)
    if mode == "calc":
        c1, c2 = box.columns(2)
        h = num(t("height_cm"), "height_cm", 160.0, 100.0, 230.0, 0.5, container=c1, format="%.1f")
        w = num(t("weight_kg"), "weight_kg", 65.0, 25.0, 250.0, 0.5, container=c2, format="%.1f")
        value = scores.bmi(w, h)
    else:
        value = num(t("bmi_value"), "bmi_direct", 25.0, 12.0, 70.0, 0.1, container=box, format="%.1f")
    who, asia = scores.bmi_band(value), scores.bmi_band(value, asian=True)
    box.caption(t("bmi_is", bmi=f"{value:.1f}", who=t(who), asia=t(asia)))
    return float(value)


# ---------------------------------------------------------------- data and models (cached for all users)
@st.cache_data(show_spinner=False)
def pima():
    return data.load_pima()


@st.cache_data(show_spinner=False)
def pima_raw():
    return data.load_pima(raw=True)


@st.cache_data(show_spinner=False)
def brfss():
    return data.load_brfss()


@st.cache_resource(show_spinner=False)
def _fitted(dataset: str, key: str, full: bool = False) -> models.Fitted:
    return models.fit(dataset, key, full=full)


def fitted(dataset: str, key: str = models.RISK_MODEL, full: bool = False) -> models.Fitted:
    with st.spinner(t("training")):
        return _fitted(dataset, key, full)


@st.cache_data(show_spinner=False)
def v1_replica() -> dict:
    return models.v1_replica()


@st.cache_data(show_spinner=False)
def importance(dataset: str, key: str, full: bool = False):
    return models.importance(_fitted(dataset, key, full))


@st.cache_data(show_spinner=False)
def tree_png(dataset: str) -> bytes:
    from . import viz
    f = _fitted(dataset, "tree", False)
    names = [i18n.translate("f_" + c, "en") for c in f.cols]       # PNG: Latin fonts only
    return viz.tree_png(models.tree_model(f), names, ["No diabetes", "Diabetes"])


# ---------------------------------------------------------------- saved results (this browser session only)
def save_result(kind: str, payload: dict) -> None:
    st.session_state.setdefault("results", {})[kind] = payload


def results() -> dict:
    return st.session_state.get("results", {})


def feat(name: str) -> str:
    return t("f_" + name)


def pct(x: float, nd: int = 0) -> str:
    return f"{x * 100:.{nd}f}%"


def safety_note(key: str = "safety_short") -> None:
    st.markdown(f'<div class="dr-safe">⚕️ {html.escape(t(key))}</div>', unsafe_allow_html=True)


BAND_CLASS = {"band_lower": "dr-low", "band_average": "dr-mid", "band_higher": "dr-high",
              "low": "dr-low", "moderate": "dr-mid", "high": "dr-high",
              "normal": "dr-low", "prediabetes": "dr-mid", "diabetes_unconfirmed": "dr-high",
              "diabetes_consistent": "dr-high", "none": "dr-info"}


def risk_box(big: str, label: str, band: str, sub: str = "") -> None:
    cls = BAND_CLASS.get(band, "dr-info")
    sub_html = f'<div class="lbl" style="margin-top:4px">{html.escape(sub)}</div>' if sub else ""
    st.markdown(f'<div class="dr-risk {cls}"><div class="lbl">{html.escape(label)}</div>'
                f'<div class="big">{html.escape(big)}</div>{sub_html}</div>', unsafe_allow_html=True)


def chart(fig, key: str) -> None:
    st.plotly_chart(fig, key=key, config={"displayModeBar": False, "responsive": True})


def report_link() -> None:
    st.caption("📝 " + t("saved_to_report"))
    st.page_link("views/report.py", label=t("open_report") + " →")


# ---------------------------------------------------------------- chrome
def inject_css():
    st.markdown(branding.css(rtl=is_rtl()), unsafe_allow_html=True)


def header():
    svg = branding.LOGO_SVG.replace('width="64" height="64"', 'width="46" height="46"')
    st.markdown(
        f"""<div class="as-header">{svg}
        <div><div class="t1">{html.escape(t('app_name'))}</div>
        <div class="t2">{html.escape(t('tagline'))}</div></div>
        <div class="pill">{html.escape(t('by_ibtidaa'))}</div></div>
        <div class="as-spectrum"></div>""",
        unsafe_allow_html=True,
    )


def footer():
    year = datetime.now().year
    st.markdown(
        f"""<div class="as-footer">{html.escape(t('footer_rights', year=year))}<br>
        <a href="{branding.COMPANY_SITE}" target="_blank">ibtidaatech.com</a> ·
        <a href="mailto:{branding.COMPANY_EMAIL}">{branding.COMPANY_EMAIL}</a> ·
        {branding.APP_NAME} v{branding.APP_VERSION}</div>""",
        unsafe_allow_html=True,
    )


def stat_cards(items) -> None:
    """Number cards that wrap long labels and keep numbers left-to-right (also in Urdu).

    items: iterable of (label, value, sub) where sub is optional small text such as the year.
    """
    cells = []
    for label, value, *rest in items:
        sub = rest[0] if rest else ""
        sub_html = f'<div class="s"><b>{html.escape(str(sub))}</b></div>' if sub else ""
        cells.append(f'<div class="as-stat"><div class="l">{html.escape(str(label))}</div>'
                     f'<div class="v">{html.escape(str(value))}</div>{sub_html}</div>')
    st.markdown(f'<div class="as-stats">{"".join(cells)}</div>', unsafe_allow_html=True)


def sdg_badges(goals) -> str:
    chips = []
    for g in goals:
        info = branding.SDG[g]
        chips.append(
            f'<a class="as-sdg" href="{branding.SDG_URL.format(n=g)}" target="_blank">'
            f'<b style="background:{info["color"]}">SDG {g}</b>{html.escape(t(info["key"] + "_t"))}</a>')
    return "".join(chips)


def card(title: str, body: str, color: Optional[str] = None) -> str:
    style = f' style="--c:{color}"' if color else ""
    cls = "as-card as-sdg-card" if color else "as-card"
    return f'<div class="{cls}"{style}><h4>{html.escape(title)}</h4><p>{html.escape(body)}</p></div>'


# ---------------------------------------------------------------- sidebar
def sidebar_controls():
    st.sidebar.selectbox("🌐 " + t("sidebar_language"), list(i18n.LANGUAGES), key="lang",
                         format_func=lambda k: i18n.LANGUAGES[k])


# ---------------------------------------------------------------- weather
@st.cache_data(ttl=900, show_spinner=False)
def _forecast_cached(lat: float, lon: float) -> dict:
    data = weather.fetch_forecast(lat, lon)
    if data is None:
        raise RuntimeError("weather unavailable")  # exceptions are not cached -> retried next run
    return data


def get_forecast(lat: float, lon: float) -> Optional[dict]:
    try:
        return _forecast_cached(round(lat, 2), round(lon, 2))
    except Exception:
        return None


@st.cache_data(ttl=86400, show_spinner=False)
def _geocode_cached(q: str, lang_code: str) -> list:
    return weather.geocode(q, lang_code)


@st.cache_data(ttl=86400, show_spinner=False)
def _reverse_cached(lat: float, lon: float, lang_code: str) -> Optional[str]:
    return weather.reverse_geocode(lat, lon, lang_code)


def _place() -> dict:
    if "place" not in st.session_state:
        st.session_state["place"] = dict(weather.DEFAULT_PLACE, source="default")
    return st.session_state["place"]


def location_controls(container):
    """GPS toggle with city-search fallback. Updates st.session_state['place']."""
    place = _place()
    gps_on = container.toggle("📍 " + t("use_gps"), key="use_gps",
                              disabled=get_geolocation is None)
    gps_ok = False
    if gps_on and get_geolocation is not None:
        with container:
            raw = get_geolocation(component_key="as_geolocation")
        coords, err = weather.parse_geolocation(raw)
        if coords:
            lat, lon = coords
            if place.get("source") != "gps" or abs(place["lat"] - lat) > 1e-3 or abs(place["lon"] - lon) > 1e-3:
                name = _reverse_cached(round(lat, 3), round(lon, 3), lang()) or f"{lat:.3f}, {lon:.3f}"
                st.session_state["place"] = {"name": name, "lat": lat, "lon": lon, "source": "gps"}
            container.caption("✅ " + t("gps_using"))
            gps_ok = True
        elif err:
            container.warning(t("gps_denied", msg=err))
        else:
            container.caption("⏳ " + t("gps_waiting"))
    if not gps_ok:
        q = container.text_input("🔎 " + t("city_search"), key="city_q", placeholder="Mumbai, Delhi, Patna…")
        if q and len(q.strip()) >= 2:
            results = _geocode_cached(q.strip(), lang())
            if results:
                labels = [r["name"] for r in results]
                choice = container.selectbox(t("city_choose"), labels, key="city_pick")
                sel = results[labels.index(choice)] if choice in labels else results[0]
                if place.get("name") != sel["name"] or place.get("source") != "city":
                    st.session_state["place"] = dict(sel, source="city")
            else:
                container.caption(t("city_none", q=q))


def _locale() -> str:
    return {"en": "en-IN", "hi": "hi-IN", "ur": "ur-PK"}[lang()]


def weather_card(full: bool = False):
    """Live date/time + current weather (+3-day forecast and farm hint when full=True)."""
    place = _place()
    fc = get_forecast(place["lat"], place["lon"])
    rtl = is_rtl()
    b = branding.BRAND
    tz = (fc or {}).get("timezone") or ""
    labels = {
        "place": place["name"],
        "local": t("local_time_at", place=place["name"].split(",")[0]),
        "device": t("your_time"),
        "unavailable": t("weather_unavailable"),
    }
    weather_html = f'<div class="muted">{html.escape(labels["unavailable"])}</div>'
    if fc:
        cur = fc.get("current", {})
        daily = fc.get("daily", {})
        key, emoji = weather.describe_code(cur.get("weather_code"))
        rain = (daily.get("precipitation_probability_max") or [None])[0]

        def fmt(v, unit, nd=0):
            return "–" if v is None else f"{v:.{nd}f}{unit}"

        weather_html = f"""
        <div class="now"><span class="emoji">{emoji}</span>
          <span class="temp">{fmt(cur.get('temperature_2m'), '°C')}</span>
          <span class="desc">{html.escape(t(key))}</span></div>
        <div class="grid">
          <div><small>{html.escape(t('feels_like'))}</small><b>{fmt(cur.get('apparent_temperature'), '°C')}</b></div>
          <div><small>{html.escape(t('humidity'))}</small><b>{fmt(cur.get('relative_humidity_2m'), '%')}</b></div>
          <div><small>{html.escape(t('wind'))}</small><b>{fmt(cur.get('wind_speed_10m'), ' km/h')}</b></div>
          <div><small>{html.escape(t('rain_chance'))}</small><b>{fmt(rain, '%')}</b></div>
        </div>"""
        if full:
            days = []
            for i, d in enumerate((daily.get("time") or [])[:3]):
                k2, e2 = weather.describe_code((daily.get("weather_code") or [None] * 3)[i])
                hi = (daily.get("temperature_2m_max") or [None] * 3)[i]
                lo = (daily.get("temperature_2m_min") or [None] * 3)[i]
                pr = (daily.get("precipitation_probability_max") or [None] * 3)[i]
                days.append(f'<div class="day"><div class="dname" data-date="{d}"></div>'
                            f'<div class="demoji">{e2}</div><div>{fmt(hi, "°")} / {fmt(lo, "°")}</div>'
                            f'<small>☔ {fmt(pr, "%")}</small></div>')
            weather_html += f"""
            <div class="sub">{html.escape(t('forecast_3day'))}</div><div class="days">{''.join(days)}</div>"""
        weather_html += f'<div class="src">{html.escape(t("weather_source"))}</div>'

    height = (380 if fc else 200) if full else (300 if fc else 190)
    doc = f"""<!DOCTYPE html><html dir="{'rtl' if rtl else 'ltr'}"><head><meta charset="utf-8">
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Nastaliq+Urdu&family=Noto+Sans+Devanagari&display=swap');
body{{margin:0;font-family:{"'Noto Nastaliq Urdu'," if rtl else ""}'Segoe UI','Noto Sans Devanagari',Inter,sans-serif;color:{b['ink']};background:transparent}}
.card{{background:linear-gradient(160deg,#ffffff 0%,#eef4fb 100%);border:1px solid {b['border']};border-radius:14px;padding:12px 14px}}
.place{{font-weight:700;color:{b['primary']};font-size:{15 if full else 13}px;margin-bottom:2px}}
.clock{{font-size:{26 if full else 20}px;font-weight:700;color:{b['primary']};letter-spacing:.5px}}
.date{{font-size:12px;color:{b['muted']}}} .muted{{font-size:12px;color:{b['muted']};margin-top:6px}}
.dev{{font-size:11px;color:{b['muted']};margin-top:2px}}
.now{{display:flex;align-items:center;gap:8px;margin-top:8px}} .emoji{{font-size:{30 if full else 24}px}}
.temp{{font-size:{26 if full else 20}px;font-weight:700}} .desc{{font-size:13px;color:{b['muted']}}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;margin-top:6px}}
.grid div{{display:flex;flex-direction:column}} small{{color:{b['muted']};font-size:11px}} .grid b{{font-size:13px}}
.et0{{font-size:12px;margin-top:6px}} .sub{{font-weight:600;margin-top:10px;font-size:13px;color:{b['primary']}}}
.days{{display:flex;gap:8px;margin-top:6px}} .day{{flex:1;background:#fff;border:1px solid {b['border']};border-radius:10px;padding:6px;text-align:center;font-size:12px}}
.demoji{{font-size:20px}} .dname{{font-weight:600;font-size:12px}}
.hint{{margin-top:10px;background:#fff8ec;border:1px solid #f6d9a8;border-radius:10px;padding:8px 10px;font-size:12.5px}}
.src{{font-size:10px;color:{b['muted']};margin-top:6px;text-align:end}}
</style></head><body><div class="card">
<div class="place">📍 {html.escape(labels['place'])}</div>
<div class="clock" id="clk">--:--</div><div class="date" id="dt"></div>
<div class="dev" id="dev"></div>
{weather_html}
</div>
<script>
const LOCALE={json.dumps(_locale())}, TZ={json.dumps(tz)};
const LOCAL_LABEL={json.dumps(labels['local'])}, DEV_LABEL={json.dumps(labels['device'])};
function fmt(d, opts){{ try {{ return new Intl.DateTimeFormat(LOCALE, opts).format(d); }} catch(e) {{ return new Intl.DateTimeFormat('en-IN', opts).format(d); }} }}
function tick(){{
  const now=new Date();
  const zone = TZ ? {{timeZone: TZ}} : {{}};
  document.getElementById('clk').textContent = fmt(now, Object.assign({{hour:'2-digit',minute:'2-digit',second:'2-digit'}}, zone));
  document.getElementById('dt').textContent = (TZ ? LOCAL_LABEL + ' · ' : '') + fmt(now, Object.assign({{weekday:'long',day:'numeric',month:'long',year:'numeric'}}, zone));
  document.getElementById('dev').textContent = DEV_LABEL + ': ' + fmt(now, {{weekday:'short',hour:'2-digit',minute:'2-digit'}});
}}
tick(); setInterval(tick, 1000);
document.querySelectorAll('.dname').forEach(el => {{
  const d = new Date(el.dataset.date + 'T12:00:00');
  el.textContent = fmt(d, {{weekday:'short', day:'numeric'}});
}});
</script></body></html>"""
    html_frame(doc, height)
