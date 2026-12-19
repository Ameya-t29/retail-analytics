"""UI styling: custom CSS, card containers and the chart theme (Linear / Stripe / Vercel look)."""
import altair as alt
import streamlit as st

BLUE = "#2563EB"
INK = "#0F172A"
SLATE = "#64748B"
BORDER = "#E2E8F0"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* ---------- Base canvas + typography (font set on containers only, so Material icons keep their own font) ---------- */
html, body, .stApp, [data-testid="stMarkdownContainer"], label, button, input, textarea {
    font-family: 'Inter', -apple-system, 'Segoe UI', sans-serif;
}
.stApp { background: #F8FAFC; color: #0F172A; }
.block-container { padding-top: 3.5rem; padding-bottom: 2rem; max-width: 1280px; }

/* Page title and section headings */
h1 { font-size: 30px !important; font-weight: 700 !important; letter-spacing: -0.02em; color: #0F172A !important;
     padding: 0.25rem 0 0.5rem 0 !important; }
h2, h3 { font-size: 18px !important; font-weight: 600 !important; letter-spacing: -0.01em; color: #1E293B !important;
         padding: 0.25rem 0 0.4rem 0 !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: #64748B !important; }

/* ---------- Top navigation: tinted bar, dark readable tabs ---------- */
:root { color-scheme: light; }
[data-testid="stHeader"] { background: #EEF2F6 !important; border-bottom: 1px solid #CBD5E1 !important; }
nav[data-testid="stTopNav"] { background: transparent !important; }
a[data-testid="stTopNavLink"], a[data-testid="stTopNavLink"] * {
    color: #334155 !important; font-weight: 500 !important; opacity: 1 !important; }
a[data-testid="stTopNavLink"] { border-radius: 8px; border-bottom: 2px solid transparent;
    transition: color .15s ease, background .15s ease, border-color .15s ease; }
a[data-testid="stTopNavLink"]:hover { background: #E2E8F0 !important; }
a[data-testid="stTopNavLink"]:hover, a[data-testid="stTopNavLink"]:hover * { color: #0F172A !important; }
a[data-testid="stTopNavLink"][aria-current="page"] { background: #DBEAFE !important;
    border-bottom: 2px solid #2563EB; border-radius: 8px 8px 0 0; }
a[data-testid="stTopNavLink"][aria-current="page"], a[data-testid="stTopNavLink"][aria-current="page"] * {
    color: #1D4ED8 !important; font-weight: 600 !important; opacity: 1 !important; }

/* ---------- KPI cards ---------- */
[data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px;
    padding: 20px 24px; min-height: 124px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    transition: border-color .15s ease, box-shadow .15s ease, transform .15s ease; }
[data-testid="stMetric"]:hover { border-color: #CBD5E1; box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06); transform: translateY(-1px); }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { color: #64748B !important; font-size: 13px !important; font-weight: 500 !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * { color: #0F172A !important; font-size: 28px !important;
    font-weight: 700 !important; font-variant-numeric: tabular-nums; letter-spacing: -0.01em; }
/* Delta pills: soft green / soft red */
[data-testid="stMetricDelta"] { display: inline-flex !important; align-items: center; gap: 2px; width: fit-content;
    padding: 2px 10px; border-radius: 999px; font-size: 12px !important; font-weight: 600 !important; margin-top: 6px; }
[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) { background: #DCFCE7; color: #16A34A !important; }
[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) { background: #FEE2E2; color: #DC2626 !important; }
[data-testid="stMetricDelta"] * { color: inherit !important; font-size: 12px !important; }

/* ---------- Cards (st.container(border=True, key="card_...")) ---------- */
[class*="st-key-card"] { background: #FFFFFF; border: 1px solid #E2E8F0 !important; border-radius: 12px !important;
    padding: 20px !important; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04); }

/* ---------- Widgets: labels, segmented radio, buttons, inputs ---------- */
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] * { color: #475569 !important; font-size: 13px !important; font-weight: 500 !important; }
[data-testid="stRadioGroup"] { background: #F1F5F9; border: 1px solid #E2E8F0; border-radius: 10px; padding: 3px; gap: 2px !important; width: fit-content; }
[data-testid="stRadioGroup"] label[data-testid="stRadioOption"] { padding: 5px 14px; border-radius: 8px; margin: 0 !important;
    cursor: pointer; transition: background .15s ease, box-shadow .15s ease; }
[data-testid="stRadioGroup"] label[data-testid="stRadioOption"] > div > div:first-child { display: none; }   /* hide the round dot */
[data-testid="stRadioGroup"] label[data-testid="stRadioOption"] p { color: #64748B; font-weight: 500; font-size: 13px; }
[data-testid="stRadioGroup"] label[data-testid="stRadioOption"]:hover p { color: #0F172A; }
[data-testid="stRadioGroup"] label[data-testid="stRadioOption"][data-selected="true"] { background: #FFFFFF; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.12); }
[data-testid="stRadioGroup"] label[data-testid="stRadioOption"][data-selected="true"] p { color: #2563EB; font-weight: 600; }

[data-testid="stSlider"] [data-testid="stSliderThumbValue"], [data-testid="stSlider"] [data-testid="stSliderThumbValue"] * { color: #2563EB !important; font-weight: 600; font-size: 12px; }
[data-testid="stSliderTickBarMin"], [data-testid="stSliderTickBarMax"] { color: #94A3B8 !important; font-size: 11px !important; }

[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"], [data-testid="stDownloadButton"] button {
    border-radius: 8px; font-weight: 500; transition: all .15s ease; }
[data-testid="stBaseButton-secondary"] { background: #FFFFFF; border: 1px solid #E2E8F0; color: #0F172A; }
[data-testid="stBaseButton-secondary"]:hover { border-color: #2563EB; color: #2563EB; background: #EFF6FF; }
[data-testid="stBaseButton-primary"] { background: #2563EB; border: 1px solid #2563EB; color: #FFFFFF; }
[data-testid="stBaseButton-primary"]:hover { background: #1D4ED8; border-color: #1D4ED8; }
/* Text inputs: always white with dark text */
[data-testid="stTextInput"] div[data-baseweb="input"], [data-testid="stTextInput"] div[data-baseweb="base-input"],
[data-testid="stNumberInput"] div[data-baseweb="input"], [data-testid="stNumberInput"] div[data-baseweb="base-input"],
[data-baseweb="select"] > div {
    background-color: #FFFFFF !important; border: 1px solid #CBD5E1 !important; border-radius: 8px !important; }
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input {
    background-color: #FFFFFF !important; color: #0F172A !important; -webkit-text-fill-color: #0F172A; caret-color: #2563EB; }
[data-testid="stTextInput"] input::placeholder, [data-testid="stNumberInput"] input::placeholder {
    color: #94A3B8 !important; -webkit-text-fill-color: #94A3B8; opacity: 1 !important; }
[data-testid="stTextInput"] div[data-baseweb="input"]:focus-within, [data-testid="stNumberInput"] div[data-baseweb="input"]:focus-within,
[data-baseweb="select"] > div:focus-within { border-color: #2563EB !important; box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12) !important; }

/* Metric cards nested inside a card: flat, no double border */
[class*="st-key-card"] [data-testid="stMetric"] { border: none; box-shadow: none; padding: 0; min-height: 0; background: transparent; transform: none; }

/* Multiselect tags: soft blue chips */
[data-testid="stMultiSelect"] [data-tag] { background: #EFF6FF !important; border: 1px solid #BFDBFE !important; border-radius: 6px !important; }
[data-testid="stMultiSelect"] [data-tag], [data-testid="stMultiSelect"] [data-tag] * { color: #1D4ED8 !important; }

/* Chart tooltips (Vega) */
#vg-tooltip-element { background: #FFFFFF !important; color: #0F172A !important; border: 1px solid #E2E8F0 !important;
    border-radius: 8px !important; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.10) !important; font-family: 'Inter', sans-serif !important; }
#vg-tooltip-element td.key { color: #64748B !important; }

/* ---------- Tables, expanders, alerts ---------- */
[data-testid="stDataFrame"] { border: 1px solid #E2E8F0; border-radius: 10px; overflow: hidden; background: #FFFFFF; }

/* Expander (the question history): light header, readable text */
[data-testid="stExpander"] { background-color: #FFFFFF !important; border: 1px solid #E2E8F0 !important; border-radius: 10px !important; overflow: hidden; }
[data-testid="stExpander"] details, [data-testid="stExpander"] details > div { background-color: #FFFFFF !important; }
[data-testid="stExpander"] summary { background-color: #F1F5F9 !important; }
[data-testid="stExpander"] details[open] > summary { border-bottom: 1px solid #E2E8F0; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p, [data-testid="stExpander"] summary span,
[data-testid="stExpander"] summary svg { color: #0F172A !important; fill: #0F172A !important; font-weight: 600; }
[data-testid="stExpanderDetails"], [data-testid="stExpanderDetails"] p, [data-testid="stExpanderDetails"] li { color: #1E293B !important; }
[data-testid="stAlert"] { border-radius: 10px; }

/* Light scrollbars */
* { scrollbar-color: #CBD5E1 #F1F5F9; scrollbar-width: thin; }
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-track { background: #F1F5F9; }
::-webkit-scrollbar-thumb { background: #CBD5E1; border-radius: 8px; border: 2px solid #F1F5F9; }
hr { border-color: #E2E8F0; }
</style>
"""


SEGMENT_COLORS = {"Champions": "#2563EB", "Loyal": "#14B8A6", "New / Occasional": "#0EA5E9",
                  "At Risk": "#F59E0B", "Lost / Low Value": "#94A3B8"}


def force_light_theme():
    """Use the light theme even when .streamlit/config.toml is not found (e.g. app started from another folder)."""
    from streamlit import config

    for key, value in {"base": "light", "primaryColor": BLUE, "backgroundColor": "#F8FAFC",
                       "secondaryBackgroundColor": "#FFFFFF", "textColor": INK}.items():
        config.set_option(f"theme.{key}", value)


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def card(name: str):
    """A white bordered card. Use as: with card('revenue'): ..."""
    return st.container(border=True, key=f"card_{name}")


# ------------------------------------------------------------------- charts
def _theme():
    return {
        "config": {
            "background": "#FFFFFF",
            "view": {"stroke": "transparent"},
            "font": "Inter, sans-serif",
            "axis": {"labelColor": SLATE, "labelFontSize": 11, "titleColor": SLATE, "titleFontSize": 11,
                     "titleFontWeight": 500, "domain": False, "ticks": False, "gridColor": BORDER,
                     "gridDash": [3, 3], "gridWidth": 1, "labelPadding": 6},
            "axisX": {"grid": False},
            "axisY": {"grid": True},
            "legend": {"labelColor": SLATE, "labelFontSize": 12, "titleColor": SLATE, "symbolType": "circle"},
            "range": {"category": ["#2563EB", "#0EA5E9", "#14B8A6", "#F59E0B", "#8B5CF6", "#EC4899"]},
        }
    }


alt.themes.register("retail_light", _theme)
alt.themes.enable("retail_light")


def show(chart, **kwargs):
    """Render an Altair chart with our theme (theme=None so Streamlit does not override it)."""
    st.altair_chart(chart, theme=None, width="stretch", **kwargs)