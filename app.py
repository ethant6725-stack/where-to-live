"""The Relocation Terminal: where should a finance graduate live?

A Streamlit website. The visitor opens an "account" (family, weather, salary),
allocates $100 across seven factors (or takes a short risk-profile quiz that
suggests an allocation), and every US county gets a fit score from 0 to 100.
Run it with
    streamlit run app.py
"""
import html
import json

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import importlib
from pathlib import Path

import fit

# Streamlit reruns app.py after a code update but can keep an old fit module in memory
# (seen on Streamlit Cloud). Reload fit whenever its file has changed since it was loaded.
_fit_mtime = Path(fit.__file__).stat().st_mtime
if getattr(fit, "_loaded_mtime", None) != _fit_mtime:
    fit = importlib.reload(fit)
    fit._loaded_mtime = _fit_mtime
from fit import COLORS, FACTORS, ORDER  # noqa: E402

st.set_page_config(page_title="The Relocation Terminal | Where should a finance graduate live?",
                   page_icon="📈", layout="wide", initial_sidebar_state="collapsed")

ss = st.session_state
GOLD, SILVER = "#F5B700", "#cbd5e1"          # the two counties in a comparison
TEXT, MUTED, GRID = "#E6EDF7", "#93A4BF", "rgba(148,163,184,0.16)"
UNRANKED_GRAY = "#2b3445"
MAP_SCALE = [[0.0, "#2a2208"], [0.25, "#5c4708"], [0.5, "#9a7406"], [0.75, "#d9a300"], [1.0, "#ffe08a"]]
BUDGET, STEP = 100, 5



def _esc(text):
    """Streamlit reads a pair of $ signs in Markdown as math; escape them so money shows as money."""
    return text.replace("$", "\\$")


def md(text):
    st.markdown(_esc(text))


def note_box(kind, text):
    getattr(st, kind)(_esc(text))

# ----------------------------------------------------------------------------- data
@st.cache_data
def load_data(version):
    return fit.load()


@st.cache_data
def load_features(version):
    gj = json.loads((fit.DATA / "site_counties.geojson").read_text())
    return {f["id"]: f for f in gj["features"]}


DATA_VERSION = max(p.stat().st_mtime for p in fit.DATA.glob("site_*"))
counties, temps, rent_hist = load_data(DATA_VERSION)
LABEL = dict(zip(counties["GEOID"], counties["label"]))
STATES = sorted(counties["USPS"].unique())
REGIONS = ["All", "Northeast", "Midwest", "South", "West"]
ALL_IDS = counties.sort_values(["USPS", "NAME"])["GEOID"].tolist()

# ----------------------------------------------------------------------------- content
PERSONAS = {
    "rent": ("THE VALUE INVESTOR", "You buy low. Every dollar you don't spend on rent is a dollar that compounds."),
    "burden": ("THE FUNDAMENTALS ANALYST", "You read rent the way an analyst reads a P/E ratio: price against local "
                                           "earnings, not price alone."),
    "jobs": ("THE GROWTH INVESTOR", "You chase momentum. You want to be where the hiring curve points up."),
    "weather": ("THE SUNSHINE TRADER", "You price in the forecast. A good month outside is worth real money to you."),
    "edu": ("THE BLUE-CHIP SCHOLAR", "You value quality. Smart, curious neighbors are your safest long-term holding."),
    "culture": ("THE EXPERIENCE COLLECTOR", "You invest in weekends. Shows, games, and galleries pay you dividends."),
    "family": ("THE HOME-BIAS HOLDER", "Like any good portfolio, yours leans toward home. Sunday dinner is non-negotiable."),
}

# Each answer awards points to one or two factors. Points become dollars (see fit.dollars_from_points).
QUIZ = [
    ("Your first bonus hits your account. What do you do with it?", [
        ("Park it in savings. Low fixed costs are freedom.", {"rent": 3}),
        ("Spend a weekend on concerts and new restaurants.", {"culture": 3}),
        ("Fly home and take the family out to dinner.", {"family": 3}),
        ("Sign up for a CFA prep course.", {"edu": 2, "jobs": 1})]),
    ("Two offers land on the same day. Which one do you sign?", [
        ("The firm in the fastest-growing metro in the country.", {"jobs": 3}),
        ("The one where a local paycheck covers the rent most easily.", {"burden": 3}),
        ("The one in a town built around a top university.", {"edu": 3}),
        ("The one a short drive from your parents.", {"family": 3})]),
    ("It's a Saturday in February. Where are you?", [
        ("On a trail in a T-shirt.", {"weather": 3}),
        ("At a hockey game, then a gallery opening.", {"culture": 3}),
        ("In a coffee shop with a library book.", {"edu": 2}),
        ("At home, happily spending nothing.", {"rent": 2})]),
    ("The lease-renewal letter arrives. What would bother you most?", [
        ("Paying more than friends elsewhere pay for twice the space.", {"rent": 3}),
        ("Rent taking a bigger bite of pay than it does for most locals.", {"burden": 3}),
        ("Nothing, as long as my weekends stay full.", {"culture": 2}),
        ("Nothing, as long as the weather stays nice.", {"weather": 2})]),
    ("Pick a five-year goal.", [
        ("Make VP before anyone in my analyst class.", {"jobs": 3}),
        ("Have a down payment saved.", {"rent": 2, "burden": 1}),
        ("Finish a master's degree on nights and weekends.", {"edu": 3}),
        ("Make it to every family birthday.", {"family": 3})]),
    ("Which headline makes your morning?", [
        ("“Mild and sunny all week.”", {"weather": 3}),
        ("“Local employers post record hiring.”", {"jobs": 2}),
        ("“Rents dip for the first time in years.”", {"rent": 2}),
        ("“Festival season opens with 40 free events.”", {"culture": 2})]),
]


# ----------------------------------------------------------------------------- state
def reset_all():
    for k in list(ss.keys()):
        del ss[k]
    ss.stage = "setup"


def finish_setup():
    ss.p_fam = None if ss.s_nofam else ss.s_county
    ss.p_temp = tuple(ss.s_temp)
    ss.p_salary = int(ss.s_salary)
    if "draft" not in ss:
        ss.draft = {k: 0 for k in ORDER}
    if ss.p_fam is None:
        ss.draft = {**ss.draft, "family": 0}
    for k in ORDER:
        ss.pop(f"al_{k}", None)
    ss.stage = "allocate"


def start_quiz():
    ss.answers = []
    ss.stage = "quiz"


def quiz_points():
    pts = {k: 0 for k in ORDER}
    for qi, j in ss.answers:
        for k, v in QUIZ[qi][1][j][1].items():
            pts[k] += v
    if ss.p_fam is None:
        pts["family"] = 0
    return pts


def answer(j):
    ss.answers = ss.answers + [(len(ss.answers), j)]
    if len(ss.answers) == len(QUIZ):
        dollars = fit.dollars_from_points(quiz_points(), BUDGET, STEP)
        ss.draft = dollars
        for k in ORDER:
            ss[f"al_{k}"] = dollars[k]
        ss.quiz_done = True
        ss.stage = "allocate"


def quiz_back():
    if ss.answers:
        ss.answers = ss.answers[:-1]
    else:
        ss.stage = "allocate"


def sync_draft(k):
    ss.draft = {**ss.draft, k: ss[f"al_{k}"]}


def execute(prefix):
    ss.p_weights = {k: int(ss[f"{prefix}_{k}"]) for k in ORDER}
    for k in ORDER:
        ss.pop(f"rb_{k}", None)
    ss.stage = "results"


def sync_temp():
    ss.p_temp = tuple(ss.wk_temp)


def sync_fam():
    ss.p_fam = ss.wk_fam


def sync_salary():
    ss.p_salary = int(ss.wk_salary)


# ----------------------------------------------------------------------------- styling
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&family=JetBrains+Mono:wght@400;700&display=swap');
:root { --bg:#0A1020; --panel:#111A2E; --panel2:#16223B; --line:rgba(148,163,184,.18);
        --gold:#F5B700; --gold2:#FFD35C; --text:#E6EDF7; --muted:#93A4BF; --up:#22C55E; --down:#EF4444; }
html, body, [data-testid="stAppViewContainer"], .stMarkdown, p, li, label, input, button, textarea {
  font-family: 'Space Grotesk', system-ui, sans-serif !important; }
[data-testid="stAppViewContainer"] {
  background: radial-gradient(1200px 600px at 10% -10%, rgba(245,183,0,.08), transparent 60%),
              radial-gradient(900px 500px at 110% 10%, rgba(56,189,248,.07), transparent 60%), var(--bg); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 1250px; }
h1, h2, h3, h4 { font-family: 'Space Grotesk', sans-serif !important; letter-spacing: -.01em; }
.mono, code { font-family: 'JetBrains Mono', monospace !important; }
.mast { border:1px solid var(--line); border-radius:14px; padding:18px 22px; position:relative; overflow:hidden;
        background: linear-gradient(135deg, rgba(245,183,0,.10), rgba(17,26,46,.9) 45%); animation: fadeUp .6s ease both; }
.mast .kicker { font-family:'JetBrains Mono',monospace; color:var(--gold); font-size:.78rem; letter-spacing:.18em; }
.mast h1 { margin:.2rem 0 .3rem 0; font-size:2.25rem; line-height:1.1; color:var(--text); }
.mast h1 span { color: var(--gold); }
.mast p { color:var(--muted); margin:0; }
.live { display:inline-block; width:8px; height:8px; border-radius:50%; background:var(--up); margin-right:6px;
        box-shadow:0 0 0 0 rgba(34,197,94,.7); animation: pulse 1.6s infinite; }
@keyframes pulse { 0%{box-shadow:0 0 0 0 rgba(34,197,94,.7)} 70%{box-shadow:0 0 0 10px rgba(34,197,94,0)} 100%{box-shadow:0 0 0 0 rgba(34,197,94,0)} }
@keyframes fadeUp { from{opacity:0; transform:translateY(14px)} to{opacity:1; transform:none} }
.ticker { border-top:1px solid var(--line); border-bottom:1px solid var(--line); background:#070C18; overflow:hidden;
          white-space:nowrap; margin:10px 0 14px 0; border-radius:8px; }
.ticker .track { display:inline-block; padding:8px 0; animation: scroll 45s linear infinite; }
.ticker:hover .track { animation-play-state: paused; }
.ticker .q { font-family:'JetBrains Mono',monospace; font-size:.85rem; margin:0 22px; color:var(--text); }
.ticker .q b { color:var(--gold); } .ticker .up { color:var(--up); } .ticker .dn { color:var(--down); }
@keyframes scroll { from{transform:translateX(0)} to{transform:translateX(-50%)} }
.stepbar { display:flex; gap:8px; margin:16px 0 6px 0; }
.stepbar div { flex:1; font-family:'JetBrains Mono',monospace; font-size:.75rem; letter-spacing:.12em; color:var(--muted);
               border-top:3px solid var(--panel2); padding-top:6px; }
.stepbar div.on { color:var(--gold); border-top-color:var(--gold); }
.qtitle { font-size:1.55rem; font-weight:700; margin:10px 0 14px 0; animation: fadeUp .4s ease both; }
div[data-testid="stButton"] button { border-radius:12px; border:1px solid var(--line); background:var(--panel);
        transition: transform .12s ease, border-color .12s ease, box-shadow .12s ease; }
div[data-testid="stButton"] button:hover { border-color:var(--gold); transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(245,183,0,.12); }
div[class*="st-key-opt"] button { min-height:96px; text-align:left; padding:16px; }
div[class*="st-key-opt"] button p, div[class*="st-key-opt"] button div { font-size:1.02rem; white-space:normal !important;
        overflow:visible !important; text-overflow:clip !important; }
div[data-testid="stButton"] button[kind="primary"] { background:var(--gold); color:#111; border-color:var(--gold); font-weight:700; }
div[data-testid="stButton"] button:disabled { opacity:.38; cursor:not-allowed; transform:none; box-shadow:none; }
.cash { border:1px solid var(--line); border-radius:12px; padding:12px 16px; background:var(--panel); margin:8px 0 4px 0; }
.cash .row { display:flex; flex-wrap:wrap; gap:4px 16px; justify-content:space-between; font-family:'JetBrains Mono',monospace; font-size:.9rem; }
.cash .track { display:flex; height:14px; border-radius:7px; overflow:hidden; background:var(--panel2); margin-top:8px; }
.cash .track div { height:100%; border-right:2px solid var(--bg); }
.cash.over { border-color: var(--down); }
.persona { border:1px solid var(--line); border-radius:14px; padding:18px; background:var(--panel); animation: fadeUp .5s ease both; }
.persona .tag { font-family:'JetBrains Mono',monospace; color:var(--muted); font-size:.75rem; letter-spacing:.16em; }
.persona .name { font-size:1.6rem; font-weight:700; color:var(--gold); margin:4px 0; }
.alloc { list-style:none; padding:0; margin:10px 0 0 0; }
.alloc li { display:flex; align-items:center; gap:10px; margin:6px 0; font-size:.95rem; }
.alloc .sw { width:12px; height:12px; border-radius:3px; flex:none; }
.alloc .bar { flex:1; height:8px; background:var(--panel2); border-radius:6px; overflow:hidden; }
.alloc .bar div { height:100%; border-radius:6px; }
.alloc .w { font-family:'JetBrains Mono',monospace; color:var(--muted); width:110px; text-align:right; }
.cards { display:grid; grid-template-columns: repeat(3, 1fr); gap:14px; margin:8px 0 6px 0; }
.card { border:1px solid var(--line); border-radius:14px; padding:16px; background:var(--panel); animation: fadeUp .5s ease both; }
.card:nth-child(2){animation-delay:.1s} .card:nth-child(3){animation-delay:.2s}
.card.first { border-color: rgba(245,183,0,.6); box-shadow: 0 0 0 1px rgba(245,183,0,.25), 0 12px 32px rgba(245,183,0,.10); }
.card .rk { font-family:'JetBrains Mono',monospace; color:var(--gold); font-size:.85rem; }
.card .nm { font-size:1.25rem; font-weight:700; margin:2px 0 8px 0; }
.card .sc { font-family:'JetBrains Mono',monospace; font-size:2rem; color:var(--text); }
.card .sc small { font-size:.9rem; color:var(--muted); }
.card .ln { color:var(--muted); font-size:.9rem; margin-top:4px; }
.hero { border:1px solid rgba(245,183,0,.45); border-radius:14px; padding:16px 20px; margin:6px 0 12px 0;
        background:linear-gradient(90deg, rgba(245,183,0,.12), transparent); animation: fadeUp .5s ease both; }
.hero .k { font-family:'JetBrains Mono',monospace; color:var(--gold); letter-spacing:.16em; font-size:.78rem; }
.hero .v { font-size:1.8rem; font-weight:700; }
.risk { display:grid; grid-template-columns: repeat(2, 1fr); gap:12px; }
.risk div { border:1px solid var(--line); border-radius:10px; padding:12px 14px; background:var(--panel); }
.risk b { font-family:'JetBrains Mono',monospace; letter-spacing:.06em; }
.risk .warn { border-top:3px solid var(--down); } .risk .good { border-top:3px solid var(--up); }
.risk .info { border-top:3px solid var(--muted); }
.note { color:var(--muted); font-size:.88rem; }
.ctitle { font-size:1.05rem; font-weight:700; color:var(--text); margin:14px 0 -4px 0; }
.fine { color:var(--muted); font-size:.8rem; }
@media (max-width: 800px) { .cards, .risk { grid-template-columns: 1fr; } .mast h1 { font-size:1.6rem; } }
</style>
"""
st.html(CSS)


def masthead(sub):
    st.html(f"""<div class="mast"><div class="kicker"><span class="live"></span>THE RELOCATION TERMINAL · FINN 43203</div>
    <h1>Where should a <span>finance graduate</span> live?</h1><p>{sub}</p></div>""")


def stepbar(active):
    names = ["01 OPEN ACCOUNT", "02 ALLOCATE $100", "03 READ THE MARKET"]
    st.html('<div class="stepbar">' + "".join(f'<div class="{"on" if i <= active else ""}">{n}</div>'
                                              for i, n in enumerate(names)) + "</div>")


def chart_layout(fig, title, height=380, x_title=None, y_title=None, legend=True):
    # The title is drawn above the chart by show(), so a wrapped legend never runs into it.
    fig.update_layout(
        meta={"title": title}, height=height, margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Space Grotesk, sans-serif", color=TEXT, size=13),
        hoverlabel=dict(bgcolor="#16223B", bordercolor="#F5B700", font=dict(color=TEXT)),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, font=dict(color=TEXT),
                    traceorder="normal"),
    )
    fig.update_xaxes(title=x_title, gridcolor=GRID, zeroline=False, color=MUTED, title_font=dict(color=MUTED),
                     automargin=True, tickfont=dict(color=MUTED))
    fig.update_yaxes(title=y_title, gridcolor=GRID, zeroline=False, color=MUTED, title_font=dict(color=MUTED),
                     automargin=True, tickfont=dict(color=TEXT))
    return fig


def show(fig, key):
    title = (fig.layout.meta or {}).get("title")
    if title:
        st.html(f'<div class="ctitle">{html.escape(title)}</div>')
    st.plotly_chart(fig, key=key, theme=None, config={"displayModeBar": False})


def fmt_value(k, v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "no data"
    return {"rent": lambda: f"${v:,.0f} a month", "burden": lambda: f"{v:.1f}% of local income",
            "jobs": lambda: f"{v:+.1f}%", "weather": lambda: f"{int(v)} of 12 months", "edu": lambda: f"{v:.1f}%",
            "culture": lambda: f"{v:.1f} per 10,000", "family": lambda: f"{v:,.0f} miles"}[k]()


def better_words(k):
    return "more months" if k == "weather" else ("closer" if k == "family" else FACTORS[k]["better"])


def allocation_editor(prefix, seed, fam, on_change=None):
    """Seven $5-step inputs that must add up to $100. Returns the dict of amounts."""
    for k in ORDER:
        if f"{prefix}_{k}" not in ss:
            ss[f"{prefix}_{k}"] = int(seed.get(k, 0))
        if k == "family" and fam is None:
            ss[f"{prefix}_{k}"] = 0
    for i, k in enumerate(ORDER):
        if i % 4 == 0:                      # a new row of four, so phones stack them in factor order
            cols = st.columns(4)
        disabled = k == "family" and fam is None
        cols[i % 4].number_input(
            f"{FACTORS[k]['name']} ($)", 0, BUDGET, step=STEP, key=f"{prefix}_{k}", disabled=disabled,
            on_change=on_change, args=(k,) if on_change else None,
            help=("Pick your family's county to fund this factor." if disabled else
                  f"{FACTORS[k]['measures']}. Better when {better_words(k)}."))
    amounts = {k: int(ss[f"{prefix}_{k}"]) for k in ORDER}
    total = sum(amounts.values())
    segs = "".join(f'<div style="width:{amounts[k]}%;background:{COLORS[k]}" title="{FACTORS[k]["name"]}"></div>'
                   for k in ORDER if amounts[k] > 0)
    state = ("over" if total > BUDGET else "")
    msg = (f"Over budget by ${total - BUDGET}" if total > BUDGET else
           f"Cash left to place: ${BUDGET - total}" if total < BUDGET else "Fully invested")
    st.html(f'<div class="cash {state}"><div class="row"><span>Invested: ${total} of ${BUDGET}</span><span>{msg}</span></div>'
            f'<div class="track">{segs}</div></div>')
    return amounts


# ----------------------------------------------------------------------------- intro
if "stage" not in ss:
    ss.stage = "intro"

if ss.stage == "intro":
    masthead("Open an account, allocate $100 across what matters to you, and we will rank every US county by fit.")
    st.write("")
    c1, c2, c3 = st.columns(3)
    for col, (k, t, d) in zip((c1, c2, c3), [
        ("01", "Open your account", "Tell us where your family lives, the temperatures you like, and the salary you expect."),
        ("02", "Allocate $100", "Spread $100 across seven factors. Not sure where to start? A six-question risk profile suggests a split."),
        ("03", "Read the market", "See your top counties, a map, a value chart, a head-to-head comparison, and whether rent fits your pay.")]):
        col.html(f'<div class="card"><div class="rk">STEP {k}</div><div class="nm">{t}</div><div class="ln">{d}</div></div>')
    st.write("")
    st.button("Open my account  →", type="primary", on_click=lambda: ss.update(stage="setup"), key="start")
    st.html('<p class="fine">Seven factors: rent, local rent burden, job outlook, comfortable weather, education, '
            'culture, and distance to family. Data from Zillow, USDA, NOAA, County Health Rankings, and the Census '
            'Bureau. Not investment advice: the trading-desk words are only a theme.</p>')
    st.stop()

# ----------------------------------------------------------------------------- step 1: account setup
if ss.stage == "setup":
    masthead("Step 1. Account opening: three quick details before you invest.")
    stepbar(0)
    st.html('<div class="qtitle">Where does your family live?</div>')
    c1, c2, c3 = st.columns([2, 3, 2])
    nofam = c3.checkbox("Family isn't a factor for me", key="s_nofam")
    stt = c1.selectbox("State", STATES, index=None, placeholder="Pick a state", key="s_state", disabled=nofam)
    opts = counties[counties["USPS"] == stt].sort_values("NAME")["GEOID"].tolist() if stt else []
    cty = c2.selectbox("County", opts, index=None, placeholder="Pick a county", format_func=lambda g: LABEL[g],
                       key="s_county", disabled=nofam or stt is None)
    st.html('<div class="qtitle">What average monthly temperature feels comfortable?</div>')
    if "s_temp" not in ss:
        ss.s_temp = (55, 75)
    st.slider("Comfortable range (°F). A month counts as comfortable when its 2015-2024 average falls inside it.",
              20, 100, key="s_temp")
    st.html('<div class="qtitle">What salary do you expect?</div>')
    if "s_salary" not in ss:
        ss.s_salary = 65000
    st.number_input("Expected annual salary before taxes (dollars). Used to check rent against your pay.",
                    20000, 500000, step=1000, key="s_salary")
    st.write("")
    ready = nofam or cty is not None
    st.button("Continue to allocation  →", type="primary", disabled=not ready, on_click=finish_setup, key="to_alloc")
    if not ready:
        note_box("caption", "Pick your family's county, or tick “Family isn't a factor for me”.")
    st.stop()

# ----------------------------------------------------------------------------- step 2: allocate
if ss.stage == "allocate":
    masthead("Step 2. You have $100 of capital. Put it where your priorities are.")
    stepbar(1)
    md("Each dollar you place on a factor is its **weight**: a factor with $30 counts three times as much "
                "as one with $10, and a factor with $0 is left out. Place all $100 in $5 steps to run the ranking.")
    if ss.get("quiz_done"):
        top = max(ORDER, key=lambda k: (ss.draft[k], -ORDER.index(k)))
        note_box("success", f"Your risk profile suggests this split ({PERSONAS[top][0].title()}). Change any amount you like.")
    st.button("Not sure? Take the 6-question risk profile", on_click=start_quiz, key="quiz_btn")
    amounts = allocation_editor("al", ss.draft, ss.p_fam, on_change=sync_draft)
    total = sum(amounts.values())
    b1, b2 = st.columns([1, 4])
    b1.button("← Back", on_click=lambda: ss.update(stage="setup"), key="back_setup")
    b2.button("Execute trades and rank counties  →", type="primary", disabled=total != BUDGET,
              on_click=execute, args=("al",), key="execute")
    st.stop()

# ----------------------------------------------------------------------------- optional quiz
if ss.stage == "quiz":
    masthead("Risk profile. Six questions, no wrong answers. Your answers suggest an allocation you can edit.")
    stepbar(1)
    qi = len(ss.answers)
    st.html(f'<div class="note mono" style="margin-top:14px;color:#F5B700;letter-spacing:.12em">QUESTION {qi + 1} OF '
            f'{len(QUIZ)}</div><div class="qtitle">{html.escape(QUIZ[qi][0])}</div>')
    cols = st.columns(2)
    for j, (text, _) in enumerate(QUIZ[qi][1]):
        cols[j % 2].button(text, key=f"opt_{qi}_{j}", width="stretch", wrap=True, on_click=answer, args=(j,))
    st.button("← Back", on_click=quiz_back, key="quiz_back")
    st.stop()

# ----------------------------------------------------------------------------- the visitor's settings
fam = ss.p_fam
lo, hi = ss.p_temp
salary = ss.p_salary
weights = {k: int(ss.p_weights.get(k, 0)) for k in ORDER}
if fam is None:
    weights["family"] = 0
table = fit.build_table(counties, temps, lo, hi, fam)
used = [k for k in ORDER if weights[k] > 0]
total_w = sum(weights[k] for k in used)


def persona_key():
    best = max(weights.values())
    return next((k for k in ORDER if weights[k] == best), "rent")


def allocation_html():
    rows = sorted(used, key=lambda k: (-weights[k], ORDER.index(k)))
    items = "".join(
        f'<li><span class="sw" style="background:{COLORS[k]}"></span><span style="width:160px">{FACTORS[k]["name"]}</span>'
        f'<span class="bar"><div style="width:{100 * weights[k] / total_w:.0f}%;background:{COLORS[k]}"></div></span>'
        f'<span class="w">${weights[k]} · {100 * weights[k] / total_w:.0f}%</span></li>' for k in rows)
    left_out = [FACTORS[k]["name"] for k in ORDER if weights[k] == 0]
    extra = f'<p class="fine">Not funded (weight 0): {", ".join(left_out)}.</p>' if left_out else ""
    if total_w != BUDGET:
        extra += (f'<p class="fine">${BUDGET - total_w} sits on a factor that is switched off (family, with no family '
                  f'county), so the shares are of the ${total_w} invested.</p>')
    return f'<ul class="alloc">{items}</ul>{extra}'


# ----------------------------------------------------------------------------- results
if total_w == 0:
    masthead("Nothing is invested, so there is nothing to rank.")
    note_box("warning", "Place your $100 in **Rebalance your portfolio** below.")
ranked, unranked = fit.score(table, weights) if total_w > 0 else (table.iloc[0:0], table)
N = len(ranked)

if total_w > 0:
    masthead(f"Fit scores for {N:,} counties, priced from your allocation. Rebalance below and the market reprices.")
    quotes = []
    for _, r in ranked.head(15).iterrows():
        arrow, cls = ("▲", "up") if r["fit"] >= 50 else ("▼", "dn")
        quotes.append(f'<span class="q"><b>#{r["us_rank"]}</b> {html.escape(r["label"]).upper()} '
                      f'<span class="{cls}">{arrow} {r["fit"]:.1f}</span></span>')
    st.html(f'<div class="ticker"><div class="track">{"".join(quotes) * 2}</div></div>')

pname, pblurb = PERSONAS[persona_key()]
c1, c2 = st.columns([5, 7])
with c1:
    st.html(f'<div class="persona"><div class="tag">YOUR INVESTOR PROFILE · FROM YOUR LARGEST POSITION</div>'
            f'<div class="name">{pname}</div><div>{pblurb}</div></div>')
    st.iframe("""
    <style>body{margin:0;font-family:'Space Grotesk',system-ui,sans-serif}
    button{background:#111A2E;color:#E6EDF7;border:1px solid rgba(148,163,184,.25);border-radius:10px;padding:8px 14px;cursor:pointer;font-size:14px}
    button:hover{border-color:#F5B700}</style>
    <button id="b" title="Plays a short bell sound">🔔 Ring the opening bell</button>
    <script>
    document.getElementById('b').onclick = () => {
      const C = new (window.AudioContext || window.webkitAudioContext)();
      [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
        const o = C.createOscillator(), g = C.createGain();
        o.type = 'sine'; o.frequency.value = f;
        const t = C.currentTime + i * 0.12;
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.25, t + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 1.6);
        o.connect(g); g.connect(C.destination); o.start(t); o.stop(t + 1.7);
      });
    };
    </script>""", height=48)
with c2:
    if total_w > 0:
        st.html(f'<div class="persona"><div class="tag">YOUR ALLOCATION · THE WEIGHT EACH FACTOR RECEIVED</div>'
                f'{allocation_html()}</div>')

with st.expander("⚖️  Rebalance your portfolio: move dollars, change comfortable temperatures, or family location"):
    note_box("caption", "Move dollars between factors in $5 steps. The new allocation applies once all $100 is placed.")
    rb = allocation_editor("rb", ss.p_weights, fam)
    rb_total = sum(rb.values())
    st.button("Apply the new allocation", type="primary", key="apply",
              disabled=rb_total != BUDGET or rb == ss.p_weights, on_click=execute, args=("rb",))
    if "wk_temp" not in ss:
        ss.wk_temp = ss.p_temp
    if "wk_fam" not in ss:
        ss.wk_fam = ss.p_fam
    d1, d2 = st.columns(2)
    d1.slider("Comfortable range, average monthly temperature (°F)", 20, 100, key="wk_temp", on_change=sync_temp)
    d2.selectbox("Family's county (for the Family factor)", [None] + ALL_IDS,
                 format_func=lambda g: "Family isn't a factor" if g is None else LABEL[g], key="wk_fam",
                 on_change=sync_fam)
    st.button("Start over", on_click=reset_all, key="restart")

if total_w == 0:
    st.stop()

# ----------------------------------------------------------------------------- tabs
tabs = st.tabs(["📊 Ranking", "🗺️ Map", "⚖️ Head to head", "💵 Paycheck check", "📘 How this works"],
               key="tab", on_change="rerun")
budget30 = salary * 0.30 / 12


def strongest(r):
    return FACTORS[max(used, key=lambda k: r[f"pts_{k}"])]["name"].lower()


# ---------------- Ranking
with tabs[0]:
    if tabs[0].open:
        f1, f2, f3 = st.columns([3, 2, 1])
        region = f1.segmented_control("Region", REGIONS, default="All", key="region", required=True)
        st_opts = ["All states"] + (sorted(counties.loc[counties["region"] == region, "USPS"].unique())
                                    if region != "All" else STATES)
        state = f2.selectbox("State", st_opts, key="state_filter")
        top_n = f3.selectbox("Show", [10, 15, 20, 50], index=0, key="top_n")
        view, where = ranked, "in the US"
        if region != "All":
            view, where = view[view["region"] == region], f"in the {region}"
        if state != "All states":
            view, where = view[view["USPS"] == state], f"in {state}"
        view = view.reset_index(drop=True)
        if view.empty:
            note_box("info", "No ranked county matches this filter. Rent, the factor with the fewest values, is missing for "
                    "most small counties.")
        else:
            best = view.iloc[0]
            st.html(f'<div class="hero"><div class="k">YOUR BEST MATCH {where.upper()}</div>'
                    f'<div class="v">{html.escape(best["label"])}</div>'
                    f'<div class="note">Fit score <span class="mono" style="color:#F5B700">{best["fit"]:.1f}</span> out of 100, '
                    f'number {best["us_rank"]:,} of {N:,} ranked counties in the US'
                    + (f' and number 1 of {len(view):,} {where}' if where != "in the US" else "") + '.</div></div>')
            cards = []
            for i, r in view.head(3).iterrows():
                lines = []
                if not pd.isna(r["rent"]):
                    lines.append(f'${r["rent"]:,.0f}/month rent, {100 * 12 * r["rent"] / salary:.0f}% of your salary')
                if fam is not None:
                    lines.append(f'{r["family_miles"]:,.0f} miles from family')
                lines.append(f"Biggest contributor: {strongest(r)}")
                cards.append(f'<div class="card{" first" if i == 0 else ""}"><div class="rk">#{i + 1} {where.upper()} · US #{r["us_rank"]}</div>'
                             f'<div class="nm">{html.escape(r["label"])}</div>'
                             f'<div class="sc">{r["fit"]:.1f}<small> / 100 fit</small></div>'
                             + "".join(f'<div class="ln">{html.escape(e)}</div>' for e in lines) + '</div>')
            st.html(f'<div class="cards">{"".join(cards)}</div>')

            top = view.head(top_n)
            fig = go.Figure()
            for k in used:
                fig.add_bar(y=top["label"], x=top[f"pts_{k}"], orientation="h", name=FACTORS[k]["name"],
                            marker=dict(color=COLORS[k], line=dict(color="#0A1020", width=2)),
                            customdata=np.stack([top[f"score_{k}"], [weights[k]] * len(top)], axis=1),
                            hovertemplate=f"<b>%{{y}}</b><br>{FACTORS[k]['name']}: %{{x:.1f}} points<br>"
                                          "score %{customdata[0]:.1f} × $%{customdata[1]} / "
                                          f"${total_w}<extra></extra>")
            fig.update_layout(barmode="stack", bargap=0.35)
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, 100])
            chart_layout(fig, f"Where each of your top {len(top)} earns its points",
                         height=max(320, 42 * len(top) + 110), x_title="Fit score points (0 to 100)", y_title="County")
            show(fig, "drivers")
            st.html('<p class="note">Each segment is one factor\'s contribution: the county\'s score on that factor times '
                    'the dollars you placed on it, divided by your total. The segments of a bar add up to its fit score.</p>')

            # value chart: fit score against rent
            vr = view.dropna(subset=["rent"])
            hl = vr.head(top_n)
            fig = go.Figure()
            fig.add_scatter(x=vr["rent"], y=vr["fit"], mode="markers", name=f"Other ranked counties {where}",
                            marker=dict(size=7, color="#64748B", opacity=0.55, line=dict(width=0)),
                            text=vr["label"], customdata=vr["us_rank"],
                            hovertemplate="<b>%{text}</b><br>rent $%{x:,.0f} a month<br>fit %{y:.1f} · US #%{customdata}<extra></extra>")
            fig.add_scatter(x=hl["rent"], y=hl["fit"], mode="markers+text", name=f"Your top {len(hl)}",
                            marker=dict(size=11, color=GOLD, line=dict(color="#0A1020", width=2)),
                            text=[f"#{i}" if i <= 3 else "" for i in range(1, len(hl) + 1)], textposition=(["top center", "bottom center", "top center"] + ["top center"] * len(hl))[:len(hl)],
                            textfont=dict(color=TEXT, size=12), customdata=hl["label"],
                            hovertemplate="<b>%{customdata}</b><br>rent $%{x:,.0f} a month<br>fit %{y:.1f}<extra></extra>")
            fig.add_vline(x=budget30, line=dict(color=MUTED, width=1, dash="dot"),
                          annotation_text=f"30% of your salary: ${budget30:,.0f}", annotation_font_color=MUTED)
            fig.update_xaxes(tickprefix="$", separatethousands=True,
                             range=[float(min(vr["rent"].min(), budget30) * 0.9),
                                    float(max(vr["rent"].quantile(0.99), budget30 * 1.2))] if len(vr) else None)
            fig.update_yaxes(range=[0, 100])
            chart_layout(fig, "Fit score against rent: the best value sits in the top-left corner", height=420,
                         x_title="Typical monthly rent, September 2026 (dollars)", y_title="Fit score (0-100)")
            show(fig, "value")
            st.html('<p class="note">Each dot is one ranked county with a Zillow rent. Higher means a better fit for you; '
                    'further left means cheaper rent. Gold dots are your top picks (the top three are numbered); dots left of '
                    'the dotted line rent for less than 30 percent of the salary you entered.</p>')

            disp = pd.DataFrame({"Rank": range(1, len(top) + 1), "US rank": top["us_rank"].values,
                                 "County": top["label"].values, "Fit score (0-100)": top["fit"].round(1).values})
            col_names = {"rent": "Rent ($ a month)", "burden": "Rent burden (% of local income)",
                         "jobs": "Job growth 2018-23 (%)", "weather": "Comfortable months (of 12)",
                         "edu": "Some college, age 25-44 (%)", "culture": "Arts businesses per 10,000",
                         "family": "Miles from family"}
            for k in ORDER:
                if k == "family" and fam is None:
                    continue
                v = top[FACTORS[k]["column"]]
                disp[col_names[k]] = ([("" if pd.isna(x) else f"${x:,.0f}") for x in v] if k == "rent"
                                      else v.round(0 if k == "family" else 1).values)
            md(f"#### Your top {len(top)} counties {where}")
            st.dataframe(disp, hide_index=True, column_config={
                "Fit score (0-100)": st.column_config.ProgressColumn("Fit score (0-100)", min_value=0, max_value=100, format="%.1f"),
                "Miles from family": st.column_config.NumberColumn(format="localized")})
            st.download_button("Download the full ranking (CSV)",
                               ranked[["us_rank", "label", "GEOID", "fit"] + [f"score_{k}" for k in used] +
                                      [FACTORS[k]["column"] for k in used]]
                               .rename(columns={"label": "county", "fit": "fit_score"}).to_csv(index=False).encode(),
                               "my_county_ranking.csv", "text/csv", key="dl")

        # market checks
        md("#### Market checks")
        items = []
        t25 = ranked.head(25).dropna(subset=["rent"])
        over = t25[t25["rent"] > budget30]
        items.append(f'<div class="warn"><b>OVER YOUR BUDGET</b><br>{len(over)} of your top {len(t25)} counties with a rent '
                     f'cost more than 30 percent of a ${salary:,} salary (${budget30:,.0f} a month).'
                     + (f' Priciest: {", ".join(html.escape(x) for x in over.nlargest(2, "rent")["label"])}.' if len(over) else "")
                     + '</div>')
        ch = ranked.dropna(subset=["rent_change_1y"])
        hot = ch[ch["rent_change_1y"] > 5].nlargest(3, "rent_change_1y")
        items.append(f'<div class="warn"><b>RENT RUNNING HOT</b><br>{(ch["rent_change_1y"] > 5).sum():,} ranked counties '
                     f'saw rent climb more than 5 percent from September 2025 to September 2026. Fastest: '
                     + ", ".join(f'{html.escape(r["label"])} (+{r["rent_change_1y"]:.1f}%)' for _, r in hot.iterrows())
                     + '.</div>')
        cool = ch[ch["rent_change_1y"] < 0]
        items.append(f'<div class="good"><b>RENT COOLING</b><br>{len(cool):,} ranked counties have lower rent than a year '
                     'ago.' + (f' Your best fit among them: {html.escape(cool.iloc[0]["label"])} (US #{cool.iloc[0]["us_rank"]}, '
                               f'{cool.iloc[0]["rent_change_1y"]:.1f}%).' if len(cool) else "") + '</div>')
        items.append(f'<div class="info"><b>OUTSIDE THE INDEX</b><br>{len(unranked):,} counties are not ranked because they '
                     'lack a number for a factor you funded, usually Zillow rent, which covers mostly larger rental '
                     'markets.</div>')
        st.html(f'<div class="risk">{"".join(items)}</div>')
        st.html(f'<p class="fine">Rent change uses Zillow\'s September 2025 and September 2026 values; '
                f'{counties["rent_change_1y"].notna().sum():,} counties have both. It is information only, not a factor.</p>')

# ---------------- Map
with tabs[1]:
    if tabs[1].open:
        feats = load_features(DATA_VERSION)
        rk_ids = ranked["GEOID"].tolist()
        un_ids = [g for g in unranked["GEOID"] if g in feats]
        fig = go.Figure()
        fig.add_choropleth(geojson={"type": "FeatureCollection", "features": [feats[g] for g in un_ids]},
                           locations=un_ids, z=[0] * len(un_ids), featureidkey="properties.GEOID",
                           colorscale=[[0, UNRANKED_GRAY], [1, UNRANKED_GRAY]], showscale=False,
                           marker_line_width=0.2, marker_line_color="#0A1020", text=[LABEL[g] for g in un_ids],
                           hovertemplate="<b>%{text}</b><br>not ranked (missing data)<extra></extra>", name="Not ranked")
        fig.add_choropleth(geojson={"type": "FeatureCollection", "features": [feats[g] for g in rk_ids]},
                           locations=rk_ids, z=ranked["fit"], featureidkey="properties.GEOID", zmin=0, zmax=100,
                           colorscale=MAP_SCALE, marker_line_width=0.2, marker_line_color="#0A1020",
                           text=ranked["label"], customdata=ranked["us_rank"],
                           hovertemplate="<b>%{text}</b><br>fit score %{z:.1f}<br>US rank %{customdata}<extra></extra>",
                           colorbar=dict(title=dict(text="Fit score<br>(0-100)", font=dict(color=TEXT)),
                                         tickfont=dict(color=MUTED), thickness=12, len=0.6), name="Fit score")
        t3 = ranked.head(3)
        fig.add_scattergeo(lat=t3["lat"], lon=t3["lon"], mode="markers+text", text=[f"#{i}" for i in range(1, len(t3) + 1)],
                           textposition="top center", textfont=dict(color="#FFFFFF", size=14),
                           marker=dict(size=13, color="#FFFFFF", line=dict(color="#0A1020", width=2), symbol="star"),
                           customdata=t3["label"], hovertemplate="<b>%{customdata}</b><extra></extra>", name="Your top 3")
        if fam is not None:
            frow = counties[counties["GEOID"] == fam].iloc[0]
            fig.add_scattergeo(lat=[frow["lat"]], lon=[frow["lon"]], mode="markers", name="Family",
                               marker=dict(size=11, color=COLORS["family"], symbol="diamond", line=dict(color="#fff", width=1)),
                               hovertemplate=f"<b>Family: {html.escape(frow['label'])}</b><extra></extra>")
        fig.update_geos(scope="usa", projection_type="albers usa", bgcolor="rgba(0,0,0,0)", showlakes=False,
                        landcolor="#0A1020", subunitcolor="#0A1020")
        chart_layout(fig, "Fit score by county (gray counties are not ranked)", height=560)
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        show(fig, "map")
        st.html('<p class="note">Brighter gold means a better fit for you. Stars mark your top three'
                + (", and the violet diamond marks your family's county" if fam is not None else "")
                + f'. The {len(unranked):,} gray counties have no number for at least one factor you funded. Outlines: '
                  'Census Bureau 2024 cartographic boundary file (1:20,000,000).</p>')

# ---------------- Head to head
with tabs[2]:
    if tabs[2].open:
        default_a = ranked.iloc[0]["GEOID"]
        default_b = fam if (fam is not None and fam != default_a) else (ranked.iloc[1]["GEOID"] if N > 1 else ALL_IDS[0])
        c1, c2 = st.columns(2)
        a = c1.selectbox("County A (gold)", ALL_IDS, index=ALL_IDS.index(default_a), format_func=LABEL.get, key="cmp_a")
        b = c2.selectbox("County B (silver)", ALL_IDS, index=ALL_IDS.index(default_b), format_func=LABEL.get, key="cmp_b")
        la, lb = LABEL[a], LABEL[b]
        facs = [k for k in ORDER if not (k == "family" and fam is None)]
        ra = table[table["GEOID"] == a].iloc[0]
        rbw = table[table["GEOID"] == b].iloc[0]

        pct = {}
        for k in facs:
            col = FACTORS[k]["column"]
            p = fit.percentile(table[col].dropna(), FACTORS[k]["better"])
            pct[k] = {g: (float(p.loc[r.name]) if r.name in p.index else np.nan) for g, r in ((a, ra), (b, rbw))}

        fa, fb = ranked.loc[ranked["GEOID"] == a], ranked.loc[ranked["GEOID"] == b]
        m1, m2 = st.columns(2)
        for mcol, lab, fr in ((m1, la, fa), (m2, lb, fb)):
            if len(fr):
                mcol.metric(f"{lab}: fit score", f"{fr.iloc[0]['fit']:.1f} / 100",
                            f"US rank {fr.iloc[0]['us_rank']:,} of {N:,}", delta_color="off", delta_arrow="off")
            else:
                mcol.metric(f"{lab}: fit score", "not ranked", "missing a factor you funded", delta_color="off",
                            delta_arrow="off")

        rows = []
        for k in facs:
            col = FACTORS[k]["column"]
            va, vb = ra[col], rbw[col]
            if pd.isna(va) or pd.isna(vb) or va == vb:
                edge = "even" if (not pd.isna(va) and va == vb) else "n/a"
            else:
                edge = "A" if ((va > vb) == (FACTORS[k]["better"] == "higher")) else "B"
            rows.append({"Factor": FACTORS[k]["name"], "Better when": better_words(k), f"A: {la}": fmt_value(k, va),
                         f"B: {lb}": fmt_value(k, vb), "Advantage": edge, "Your weight ($)": weights[k]})
        rows.append({"Factor": "Rent change, past year (info only)", "Better when": "lower",
                     f"A: {la}": ("no data" if pd.isna(ra["rent_change_1y"]) else f"{ra['rent_change_1y']:+.1f}%"),
                     f"B: {lb}": ("no data" if pd.isna(rbw["rent_change_1y"]) else f"{rbw['rent_change_1y']:+.1f}%"),
                     "Advantage": "", "Your weight ($)": None})
        st.dataframe(pd.DataFrame(rows), hide_index=True)

        names = [FACTORS[k]["name"] for k in facs]
        fig = go.Figure()
        for k, nm in zip(facs, names):
            xa, xb = pct[k][a], pct[k][b]
            if not (np.isnan(xa) or np.isnan(xb)):
                fig.add_scatter(x=[xa, xb], y=[nm, nm], mode="lines", line=dict(color="#475569", width=4),
                                showlegend=False, hoverinfo="skip")
        for lab, g, colr, sym in ((la, a, GOLD, "circle"), (lb, b, SILVER, "diamond")):
            fig.add_scatter(x=[pct[k][g] for k in facs], y=names, mode="markers", name=lab,
                            marker=dict(size=14, color=colr, symbol=sym, line=dict(color="#0A1020", width=2)),
                            hovertemplate=f"<b>{html.escape(lab)}</b><br>%{{y}}: %{{x:.1f}}<extra></extra>")
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[-3, 103], tickvals=[0, 25, 50, 75, 100])
        chart_layout(fig, "Head to head: percentile score on each factor", height=420,
                     x_title="Percentile among all US counties with data (100 is best)")
        show(fig, "cmp_dumbbell")
        st.html('<p class="note">The gap between the two markers on a row is how far apart the counties stand on that '
                'factor. Right is better on every row, whichever direction the factor runs.</p>')

        g1 = g2 = st.container()
        with g1:
            months = [c for c in rent_hist.columns if c != "GEOID"]
            mode = st.segmented_control("Rent shown as", ["Dollars a month", "Index (first shared month = 100)"],
                                        default="Dollars a month", key="rent_mode", required=True)
            series = {}
            for lab, g in ((la, a), (lb, b)):
                h = rent_hist[rent_hist["GEOID"] == g]
                if len(h):
                    series[lab] = h.iloc[0][months].astype(float)
            base = None
            if mode.startswith("Index") and series:
                both = pd.concat(series.values(), axis=1).dropna()
                base = both.index[0] if len(both) else None
            fig = go.Figure()
            for (lab, s), colr in zip(series.items(), (GOLD, SILVER) if la in series else (SILVER,)):
                colr = GOLD if lab == la else SILVER
                y = s / s[base] * 100 if base is not None else s
                fig.add_scatter(x=pd.to_datetime(months), y=y, mode="lines", name=lab, line=dict(color=colr, width=2),
                                hovertemplate=f"<b>{html.escape(lab)}</b><br>%{{x|%b %Y}}: "
                                              + ("%{y:.1f}" if base is not None else "$%{y:,.0f}") + "<extra></extra>")
            if base is not None:
                fig.add_hline(y=100, line=dict(color=MUTED, width=1, dash="dot"))
            chart_layout(fig, "Rent performance, January 2015 to September 2026", height=380, x_title="Month",
                         y_title=(f"Rent index ({base} = 100)" if base is not None else "Typical monthly rent (dollars)"))
            fig.update_layout(hovermode="x unified")
            if base is None:
                fig.update_yaxes(tickprefix="$", separatethousands=True)
            show(fig, "cmp_rent")
            st.html('<p class="note">Zillow Observed Rent Index. The index view starts both counties at 100 in the first '
                    'month both have a rent, so you can compare growth like two stock charts. A missing line means Zillow '
                    'publishes no rent for that county.</p>')
        with g2:
            mnames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            z, txt, ylab = [], [], []
            for lab, g in ((la, a), (lb, b)):
                t = temps[temps["GEOID"] == g]
                if len(t):
                    v = t.iloc[0][[f"tavg_{m:02d}" for m in range(1, 13)]].astype(float).to_numpy()
                    inr = ((v >= lo) & (v <= hi)).astype(float)
                    z.append(inr.tolist()); txt.append([f"{x:.0f}°" for x in v])
                    ylab.append(f"{lab} · {int(inr.sum())} of 12")
                else:
                    z.append([np.nan] * 12); txt.append(["n/a"] * 12); ylab.append(f"{lab} · no data")
            fig = go.Figure(go.Heatmap(z=z, x=mnames, y=ylab, text=txt, texttemplate="%{text}",
                                       textfont=dict(color=TEXT, size=13), zmin=0, zmax=1, showscale=False, xgap=3, ygap=3,
                                       colorscale=[[0, "#16223B"], [0.5, "#16223B"], [0.5, "#9a7406"], [1, "#9a7406"]],
                                       hovertemplate="%{y}<br>%{x}: %{text}<extra></extra>"))
            fig.update_yaxes(autorange="reversed", showgrid=False)
            fig.update_xaxes(showgrid=False, side="top")
            chart_layout(fig, f"Comfort calendar: average temperature by month (°F), gold months fall in {lo} to {hi}°F",
                         height=200, legend=False)
            show(fig, "cmp_temp")
            st.html('<p class="note">Each cell is a calendar month\'s average temperature over 2015 to 2024 (NOAA nClimDiv). '
                    'Gold cells fall in your comfortable range; the count after each name is the Comfortable weather '
                    'value.</p>')

# ---------------- Paycheck check
with tabs[3]:
    if tabs[3].open:
        md("#### Can a finance salary carry the rent?")
        note_box("caption", "The usual budgeting rule of thumb keeps rent at or under 30 percent of gross pay; move the slider if "
                   "your rule is different.")
        if "wk_salary" not in ss:
            ss.wk_salary = salary
        p1, p2 = st.columns(2)
        p1.number_input("Your expected annual salary, before taxes (dollars)", 20000, 500000, step=1000,
                        key="wk_salary", on_change=sync_salary)
        share = p2.slider("Most you would spend on rent (% of gross pay)", 15, 50, 30, key="share")
        sal = int(ss.wk_salary)
        budget = sal * share / 100 / 12
        with_rent = ranked.dropna(subset=["rent"])
        if with_rent.empty:
            with_rent = table.dropna(subset=["rent"])
        ok = with_rent[with_rent["rent"] <= budget]
        k1, k2, k3 = st.columns(3)
        k1.metric("Your rent budget", f"${budget:,.0f} a month")
        k2.metric("Counties within budget", f"{len(ok):,} of {len(with_rent):,}", "counties with a Zillow rent",
                  delta_color="off", delta_arrow="off")
        if N and not pd.isna(ranked.iloc[0]["rent"]):
            k3.metric(f"Your #1 match: {ranked.iloc[0]['label']}", f"{100 * 12 * ranked.iloc[0]['rent'] / sal:.0f}% of pay",
                      f"${ranked.iloc[0]['rent']:,.0f} a month", delta_color="off", delta_arrow="off")
        fig = go.Figure()
        bins = dict(start=0, end=float(np.ceil(with_rent["rent"].max() / 100) * 100), size=100)
        fig.add_histogram(x=ok["rent"], xbins=bins, name="Within budget",
                          marker=dict(color="#22C55E", line=dict(color="#0A1020", width=1)),
                          hovertemplate="$%{x} a month: %{y} counties<extra></extra>")
        fig.add_histogram(x=with_rent.loc[with_rent["rent"] > budget, "rent"], xbins=bins, name="Over budget",
                          marker=dict(color="#64748B", line=dict(color="#0A1020", width=1)),
                          hovertemplate="$%{x} a month: %{y} counties<extra></extra>")
        fig.add_vline(x=budget, line=dict(color=GOLD, width=2, dash="dash"),
                      annotation_text=f"your budget ${budget:,.0f}", annotation_font_color=GOLD)
        fig.update_layout(barmode="stack", bargap=0.05)
        cap = float(max(budget * 1.4, with_rent["rent"].quantile(0.99)))
        off = int((with_rent["rent"] > cap).sum())
        fig.update_xaxes(tickprefix="$", separatethousands=True, range=[0, cap])
        chart_layout(fig, "Typical monthly rent across counties, September 2026", height=380,
                     x_title="Typical monthly rent (dollars, $100 bins)", y_title="Number of counties")
        show(fig, "pay_hist")
        if off:
            st.html(f'<p class="note">{off} {"county" if off == 1 else "counties"} with a rent above ${cap:,.0f} a month '
                    'sit off the right edge of the chart but are counted above.</p>')
        md("#### Your best matches that fit the budget")
        okr = ranked.dropna(subset=["rent"])
        okr = okr[okr["rent"] <= budget].head(10)
        if okr.empty:
            note_box("info", "None of your ranked counties has a typical rent within this budget.")
        else:
            st.dataframe(pd.DataFrame({
                "US rank": okr["us_rank"].values, "County": okr["label"].values,
                "Fit score (0-100)": okr["fit"].round(1).values, "Rent ($ a month)": [f"${v:,.0f}" for v in okr["rent"]],
                "Rent as % of your pay": (100 * 12 * okr["rent"] / sal).round(1).values,
                "Left after rent ($ a month, before taxes)": [f"${v:,.0f}" for v in sal / 12 - okr["rent"]]}),
                hide_index=True, column_config={
                    "Fit score (0-100)": st.column_config.NumberColumn(format="%.1f"),
                    "Rent as % of your pay": st.column_config.NumberColumn(format="%.1f%%")})
        st.html('<p class="fine">Rent is Zillow\'s typical asking rent for the whole county in September 2026, not a quote '
                'for a particular apartment. Pay is before taxes; take-home pay is lower.</p>')

# ---------------- How this works
with tabs[4]:
    if tabs[4].open:
        n_all = len(counties)
        cov = {k: int(counties[FACTORS[k]["column"]].notna().sum()) for k in ORDER
               if FACTORS[k]["column"] in counties.columns}
        cov["weather"] = len(temps)
        cov["family"] = int(counties["lat"].notna().sum())
        md("### How this works")
        md(f"The site is built on the course county table (data_clean/county_table.csv): one row per US county or "
           f"county equivalent, **{n_all:,} in all**, from the Census Bureau's 2025 county gazetteer with July 2024 "
           "population estimates. Each factor below is one column added to that table by a left join on the "
           "five-digit county code (FIPS), kept as text so a code such as 05007 keeps its leading zero.\n\n"
           "**Sources already in the project folder:** Zillow rents, the USDA ERS employment and income file, the "
           "county gazetteer, and the Census population estimates. **New sources downloaded for this site on "
           "10 December 2026 and joined by county code:** NOAA nClimDiv county temperatures (Comfortable weather), "
           "County Health Rankings 2025 (Education), Census County Business Patterns 2023 (Culture), and the Census "
           "2024 county boundary file (the map).")
        md("#### The seven factors")
        st.dataframe(pd.DataFrame([{"Factor": FACTORS[k]["name"], "What it measures": FACTORS[k]["measures"],
                                    "Unit": FACTORS[k]["unit"], "Better when": better_words(k),
                                    "Source": FACTORS[k]["source"], "Date": FACTORS[k]["date"],
                                    f"Counties with a value (of {n_all:,})": cov[k]} for k in ORDER]), hide_index=True)
        fig = go.Figure(go.Bar(y=[FACTORS[k]["name"] for k in ORDER], x=[cov[k] for k in ORDER], orientation="h",
                               marker_color=[COLORS[k] for k in ORDER], text=[f"{cov[k]:,}" for k in ORDER],
                               textposition="outside", textfont=dict(color=TEXT),
                               hovertemplate="%{y}: %{x:,} counties<extra></extra>"))
        fig.update_layout(barcornerradius=4, bargap=0.35)
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[0, n_all * 1.12])
        chart_layout(fig, f"Counties with a value in each factor, out of {n_all:,}", height=320,
                     x_title="Number of counties", legend=False)
        show(fig, "coverage")

        md("#### How your answers become weights")
        md(
            "Opening the account sets three things that are **not** weights: your family's county (the starting point "
            "for the Family distance), your comfortable temperature range (which decides how many months count as "
            "comfortable), and your salary (used only by the budget checks and the Paycheck check tab).\n\n"
            f"The weights come from the allocation. You place ${BUDGET} across the seven factors in ${STEP} steps, and "
            "**each factor's weight is the number of dollars on it**. A factor with $0 is left out of the ranking. The "
            "ranking runs only when the full $100 is placed. The allocation box at the top of the results always shows "
            "the dollars and percentage shares the ranking is using right now.\n\n"
            "The risk-profile quiz is optional. Each answer awards points to one or two factors (table below). The "
            "points are turned into dollars in proportion to each factor's share of all points, in $5 steps, with the "
            "rounding leftovers going to the factors with the largest remainders so the total is exactly $100. The "
            "result only pre-fills the allocation; you can change any amount before ranking.")
        with st.expander("See the points behind every quiz answer"):
            qrows = []
            for qn, (q, opts) in enumerate(QUIZ, 1):
                for text, pts in opts:
                    qrows.append({"Question": f"{qn}. {q}", "Answer": text,
                                  "Points": ", ".join(f"{FACTORS[k]['name']} +{v}" for k, v in pts.items())})
            st.dataframe(pd.DataFrame(qrows), hide_index=True)

        md("#### How the fit score is computed")
        md(
            "1. **Keep complete counties.** A county with no number for any factor you funded is not ranked.\n"
            "2. **Score each factor from 0 to 100.** Among the ranked counties, a county's score on a factor is the "
            "percent of counties whose value is as bad as or worse than its own: the share at or below it when higher "
            "is better, the share at or above it when lower is better. The best county scores 100; ties share a score.\n"
            "3. **Average with your dollars.**\n\n"
            "    **fit score = (dollars on factor 1 × score 1 + dollars on factor 2 × score 2 + …) ÷ (total dollars invested)**\n\n"
            "4. **Rank** from the highest fit score down. The region and state filters only narrow the list: every "
            "county keeps the score it earns against all ranked counties in the US, shown in the US rank column.")
        best = ranked.iloc[0]
        ex = pd.DataFrame([{"Factor": FACTORS[k]["name"], "Value": fmt_value(k, best[FACTORS[k]["column"]]),
                            "Score (0-100)": round(best[f"score_{k}"], 1), "Your weight ($)": weights[k],
                            "Weight × score": round(weights[k] * best[f"score_{k}"], 1)} for k in used])
        md(f"**Worked example with your allocation: {best['label']}**, your number 1.")
        st.dataframe(ex, hide_index=True)
        md(f"Fit score = {ex['Weight × score'].sum():,.1f} ÷ {total_w} = **{best['fit']:.1f}**, the best of {N:,} "
                    "ranked counties. (The sum uses unrounded scores.)")

        bt = counties[counties["GEOID"] == "05007"].iloc[0]
        zero_arts = int((counties["arts_est_raw"].isna() & counties["arts_estab"].notna()).sum())
        md("#### How the data were combined")
        md(
            "Every file was downloaded from its publisher, saved unchanged with the date of the pull, and logged with "
            "its URL, size, and SHA-256 hash. A script (scripts/build_site_data.py in the repository) cleans each file "
            "and left-joins it onto the county list, so every county stays in the table:\n\n"
            f"- **Zillow rent**: county code built from the state and county codes; {cov['rent']:,} counties matched. "
            "Zillow still lists Connecticut's eight old counties, which the 2025 county list replaced with nine "
            "planning regions, so those eight rows found no match.\n"
            "- **USDA employment and income**: national and state rows removed first; job growth is the percent change "
            "in employed residents from 2018 to 2023.\n"
            "- **Local rent burden**: 12 times the September 2026 rent, divided by the county's 2022 median household "
            "income, times 100.\n"
            "- **County Health Rankings**: the file's second header row (variable codes) and the state rows removed; "
            "the share is multiplied by 100.\n"
            f"- **County Business Patterns**: rows for industry 71 (arts, entertainment, and recreation) kept; the "
            f"{zero_arts:,} counties in the file with no industry-71 row count 0 businesses; divided by the 2024 "
            "population.\n"
            "- **NOAA temperatures**: NOAA numbers the states alphabetically (Arkansas is 03), so each NOAA state "
            "number was translated to the Census state code (Arkansas is 05) by state name before the join. The ten "
            "years 2015 to 2024 were averaged into one value per county per calendar month.\n"
            "- **Distance**: computed from county center points with the haversine formula (Earth radius 3,958.8 "
            "miles).\n\n"
            f"Check county: {bt['label']} rents for ${bt['rent']:,.0f} a month, which is {bt['rent_burden']:.1f} percent "
            f"of its ${bt['median_income']:,.0f} median household income; employed residents went from "
            f"{bt['Employed_2018']:,.0f} to {bt['Employed_2023']:,.0f} ({bt['job_growth']:+.1f} percent); "
            f"{bt['some_college']:.1f} percent of adults aged 25 to 44 have some college; and it has "
            f"{bt['arts_estab']:.0f} arts businesses for {bt['POPESTIMATE2024']:,.0f} residents "
            f"({bt['arts_per_10k']:.1f} per 10,000).")

        md("#### Caveats")
        all_cols = [FACTORS[k]["column"] for k in ORDER if not (k == "family" and fam is None)]
        n_all_factors = int(table[all_cols].notna().all(axis=1).sum())
        md(
            f"- **Counties with a blank are left out.** A county with no value in any factor you fund is not ranked. "
            f"With your allocation, {N:,} counties are ranked and {len(unranked):,} are left out; funding every "
            f"factor leaves {n_all_factors:,} ranked.\n"
            f"- Zillow publishes a rent for {cov['rent']:,} of the {n_all:,} counties, mostly the larger rental markets, "
            "so a ranking that funds rent or rent burden covers those counties only. Put $0 on both to rank more.\n"
            "- Rent and local rent burden both rise with rent, so funding both counts rent twice. That is your call: "
            "rent alone asks \"is it cheap?\", rent burden asks \"is it cheap for the people who live there?\"\n"
            "- Rent burden divides 2026 rents by 2022 incomes, so it runs high where incomes have grown since 2022, "
            "and it compares rent with local pay, not with a finance salary. The Paycheck check uses your salary.\n"
            f"- Connecticut's {int((counties['USPS'] == 'CT').sum())} planning regions have no rent, rent burden, job "
            "outlook, or weather here, because Zillow, USDA, and NOAA still report Connecticut's old counties.\n"
            "- Washington, DC and Lexington city, VA have no NOAA county temperatures; Puerto Rico's 78 municipios have "
            "no data for most factors; a few very small counties (such as Kalawao County, HI) have other blanks.\n"
            "- Job outlook counts employed residents where they live, not jobs located in the county, and 2018 to 2023 "
            "spans the pandemic.\n"
            "- Culture counts businesses, not their size, so a small county with a few golf courses or campgrounds can "
            "score high per 10,000 residents.\n"
            "- A comfortable month is judged by its average temperature, which hides hot afternoons and cold nights.\n"
            "- Education is a five-year survey estimate (2019 to 2023) with a margin of error, larger in small counties.\n"
            "- Distance to family is a straight line between county center points, not driving miles.\n"
            "- Scores are relative: they depend on which counties are ranked, so funding a different set of factors can "
            "move a county's score on the factors you kept.\n"
            "- The rent-change checks use one year of Zillow data and are information only; past rent changes do not "
            "predict future ones.\n"
            "- The files cover different dates, from 2018 to September 2026.\n"
            "- The investing words (portfolio, allocation, trades) are a theme, not financial advice. The ticker, bell "
            "sound, quiz, and design are original to this site.")

st.html('<p class="fine" style="margin-top:28px;text-align:center">The Relocation Terminal · Data: Zillow, USDA ERS, '
        'NOAA NCEI, County Health Rankings &amp; Roadmaps, U.S. Census Bureau · Built with Streamlit for FINN 43203</p>')
