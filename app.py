"""The Relocation Terminal: where should a finance graduate live?

A Streamlit website that asks the visitor what matters to them, turns the
answers into weights, and ranks US counties by a fit score. Run it with
    streamlit run app.py
"""
import html
import json
import math
import random

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import fit
from fit import COLORS, FACTORS, ORDER

st.set_page_config(page_title="The Relocation Terminal | Where should a finance graduate live?",
                   page_icon="📈", layout="wide", initial_sidebar_state="collapsed")

ss = st.session_state
GOLD, VIOLET = "#F5B700", "#9887ef"          # the two counties in a comparison
TEXT, MUTED, GRID = "#E6EDF7", "#93A4BF", "rgba(148,163,184,0.16)"
UNRANKED_GRAY = "#2b3445"
MAP_SCALE = [[0.0, "#2a2208"], [0.25, "#5c4708"], [0.5, "#9a7406"], [0.75, "#d9a300"], [1.0, "#ffe08a"]]

# ----------------------------------------------------------------------------- data
@st.cache_data
def load_data(version):
    counties, temps, rent_hist = fit.load()
    return counties, temps, rent_hist


@st.cache_data
def load_features(version):
    gj = json.loads((fit.DATA / "site_counties.geojson").read_text())
    return {f["id"]: f for f in gj["features"]}


DATA_VERSION = max(p.stat().st_mtime for p in fit.DATA.glob("site_*"))
counties, temps, rent_hist = load_data(DATA_VERSION)
LABEL = dict(zip(counties["GEOID"], counties["label"]))
STATES = sorted(counties["USPS"].unique())
REGIONS = ["All", "Northeast", "Midwest", "South", "West"]

# ----------------------------------------------------------------------------- quiz content
PERSONAS = {
    "rent": ("THE VALUE INVESTOR", "You buy low. Every dollar you don't spend on rent is a dollar that compounds."),
    "jobs": ("THE GROWTH INVESTOR", "You chase momentum. You want to be where the hiring curve points up."),
    "weather": ("THE SUNSHINE TRADER", "You price in the forecast. A good month outside is worth real money to you."),
    "edu": ("THE BLUE-CHIP SCHOLAR", "You value quality. Smart, curious neighbors are your safest long-term holding."),
    "culture": ("THE EXPERIENCE COLLECTOR", "You invest in weekends. Shows, games, and galleries pay you dividends."),
    "family": ("THE HOME-BIAS HOLDER", "Like any good portfolio, yours leans toward home. Sunday dinner is non-negotiable."),
}

PAIRS = {
    frozenset({"rent", "jobs"}): {"rent": "Rent so low your budget has spare change, in a sleepy job market",
                                  "jobs": "Rent that stings, in a market where recruiters message you weekly"},
    frozenset({"rent", "weather"}): {"rent": "Save $400 a month, but you'll own an ice scraper and two snow shovels",
                                     "weather": "Pay the sunshine premium every month, wear sandals in February"},
    frozenset({"rent", "edu"}): {"rent": "The cheapest lease in the state, wherever that lands you",
                                 "edu": "A pricier lease among neighbors with degrees and opinions on books"},
    frozenset({"rent", "culture"}): {"rent": "Bank the savings and host game night at home",
                                     "culture": "Pay up to live near concert halls, stadiums, and galleries"},
    frozenset({"rent", "family"}): {"rent": "Cheap rent, but a five-hour flight home for the holidays",
                                    "family": "Pricier rent, and Sunday dinner is a 20-minute drive"},
    frozenset({"jobs", "weather"}): {"jobs": "A red-hot job market under five months of gray slush",
                                     "weather": "A so-so job market with patio weather most of the year"},
    frozenset({"jobs", "edu"}): {"jobs": "A boomtown where every firm on the block is hiring",
                                 "edu": "A brainy college town full of grad students and lecture series"},
    frozenset({"jobs", "culture"}): {"jobs": "A career rocket ship with very quiet weekends",
                                     "culture": "A steady job with a packed weekend calendar"},
    frozenset({"jobs", "family"}): {"jobs": "Your dream offer, 1,000 miles from home",
                                    "family": "A good offer, 30 minutes from home"},
    frozenset({"weather", "edu"}): {"weather": "Seventy-two and sunny all spring",
                                    "edu": "Libraries, lectures, and trivia-night champions"},
    frozenset({"weather", "culture"}): {"weather": "Perfect hiking weather every Saturday",
                                        "culture": "Front-row seats at a sold-out show every Saturday"},
    frozenset({"weather", "family"}): {"weather": "Ideal climate, but family is a plane ride away",
                                       "family": "Meh climate, but family is down the road"},
    frozenset({"edu", "culture"}): {"edu": "Neighbors who take night classes for fun",
                                    "culture": "Neighbors who run the local arts and music scene"},
    frozenset({"edu", "family"}): {"edu": "A brainy town far from home",
                                   "family": "Your hometown crowd, close to family"},
    frozenset({"culture", "family"}): {"culture": "Big-city nightlife, far from family",
                                       "family": "A quiet town near your family"},
}
PAIR_PROMPTS = ["Pick your trade.", "Which position do you take?", "Choose your side of the trade.",
                "Which deal do you sign?", "Make the call.", "Buy one, sell the other."]

WEATHER_CHOICES = [("Crisp", "40 to 60°F", 40, 60, "🧥"), ("Mild", "50 to 70°F", 50, 70, "🍂"),
                   ("Warm", "60 to 80°F", 60, 80, "🌤️"), ("Hot", "70 to 90°F", 70, 90, "☀️")]

QKEYS = ["step", "qn", "order", "pending", "cur", "lo", "hi", "flip", "family", "temp_range"]


def max_questions(n_factors):
    return 2 + sum(math.ceil(math.log2(k + 1)) for k in range(1, n_factors))


# ----------------------------------------------------------------------------- quiz state machine
def start_quiz():
    ss.update(stage="quiz", step="family", qn=1, order=[], pending=[], cur=None, lo=0, hi=0, flip=False,
              family=None, temp_range=(50, 70), hist=[])


def snapshot():
    ss.hist.append({k: (list(ss[k]) if isinstance(ss[k], list) else ss[k]) for k in QKEYS})


def go_back():
    if ss.hist:
        prev = ss.hist.pop()
        for k, v in prev.items():
            ss[k] = v


def next_insert():
    if ss.pending:
        ss.cur = ss.pending.pop(0)
        ss.lo, ss.hi = 0, len(ss.order)
        ss.flip = random.random() < 0.5
    else:
        ss.cur = None
        finish_quiz()


def choose_family(geoid):
    snapshot()
    ss.family = geoid
    ss.step, ss.qn = "weather", ss.qn + 1


def choose_weather(lo, hi):
    snapshot()
    ss.temp_range = (lo, hi)
    factors = [k for k in ORDER if not (k == "family" and ss.family is None)]
    random.shuffle(factors)
    ss.order, ss.pending = [factors[0]], factors[1:]
    ss.step, ss.qn = "pair", ss.qn + 1
    next_insert()


def answer(prefer_cur):
    snapshot()
    mid = (ss.lo + ss.hi) // 2
    if prefer_cur:
        ss.hi = mid
    else:
        ss.lo = mid + 1
    if ss.lo >= ss.hi:
        ss.order = ss.order[:ss.lo] + [ss.cur] + ss.order[ss.lo:]
        next_insert()
    else:
        ss.flip = random.random() < 0.5
    ss.qn += 1


WIDGET_KEYS = [f"wk_{k}" for k in ORDER] + ["wk_temp", "wk_fam"]


def finish_quiz():
    # The settings live in plain session keys (p_*), which Streamlit never clears;
    # the rebalance widgets (wk_*) are re-seeded from them.
    w = fit.weights_from_order(ss.order)
    ss.p_weights = {k: w.get(k, 0) for k in ORDER}
    ss.p_temp = tuple(ss.temp_range)
    ss.p_fam = ss.family
    ss.quiz_order = list(ss.order)
    for k in WIDGET_KEYS:
        ss.pop(k, None)
    ss.stage = "reveal"


def sync_weight(k):
    ss.p_weights = {**ss.p_weights, k: ss[f"wk_{k}"]}


def sync_temp():
    ss.p_temp = tuple(ss.wk_temp)


def sync_fam():
    ss.p_fam = ss.wk_fam


def to_results():
    ss.stage = "results"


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

/* masthead */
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

/* ticker */
.ticker { border-top:1px solid var(--line); border-bottom:1px solid var(--line); background:#070C18; overflow:hidden;
          white-space:nowrap; margin:10px 0 14px 0; border-radius:8px; }
.ticker .track { display:inline-block; padding:8px 0; animation: scroll 45s linear infinite; }
.ticker:hover .track { animation-play-state: paused; }
.ticker .q { font-family:'JetBrains Mono',monospace; font-size:.85rem; margin:0 22px; color:var(--text); }
.ticker .q b { color:var(--gold); } .ticker .up { color:var(--up); } .ticker .dn { color:var(--down); }
@keyframes scroll { from{transform:translateX(0)} to{transform:translateX(-50%)} }

/* quiz */
.qbar { display:flex; justify-content:space-between; align-items:center; font-family:'JetBrains Mono',monospace;
        color:var(--gold); font-size:.8rem; letter-spacing:.12em; margin:18px 0 6px 0; }
.progress { height:6px; background:var(--panel2); border-radius:6px; overflow:hidden; margin-bottom:14px; }
.progress div { height:100%; background:linear-gradient(90deg,var(--gold),var(--gold2)); transition: width .4s ease; }
.qtitle { font-size:1.6rem; font-weight:700; margin:6px 0 14px 0; animation: fadeUp .4s ease both; }
.vs { text-align:center; font-family:'JetBrains Mono',monospace; color:var(--muted); padding-top:38px; }
div[data-testid="stButton"] button { border-radius:12px; border:1px solid var(--line); background:var(--panel);
        transition: transform .12s ease, border-color .12s ease, box-shadow .12s ease; }
div[data-testid="stButton"] button:hover { border-color:var(--gold); transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(245,183,0,.12); }
div[class*="st-key-ticket"] button { min-height:120px; font-size:1.05rem; text-align:left; padding:18px; }
div[class*="st-key-ticket"] button p { font-size:1.05rem; white-space:normal !important; overflow:visible !important; text-overflow:clip !important; }
div[class*="st-key-ticket"] button div { white-space:normal !important; overflow:visible !important; text-overflow:clip !important; }
div[data-testid="stButton"] button[kind="primary"] { background:var(--gold); color:#111; border-color:var(--gold); font-weight:700; }

/* cards */
.persona { border:1px solid var(--line); border-radius:14px; padding:18px; background:var(--panel); animation: fadeUp .5s ease both; }
.persona .tag { font-family:'JetBrains Mono',monospace; color:var(--muted); font-size:.75rem; letter-spacing:.16em; }
.persona .name { font-size:1.7rem; font-weight:700; color:var(--gold); margin:4px 0; }
.alloc { list-style:none; padding:0; margin:10px 0 0 0; }
.alloc li { display:flex; align-items:center; gap:10px; margin:6px 0; font-size:.95rem; }
.alloc .sw { width:12px; height:12px; border-radius:3px; flex:none; }
.alloc .bar { flex:1; height:8px; background:var(--panel2); border-radius:6px; overflow:hidden; }
.alloc .bar div { height:100%; border-radius:6px; }
.alloc .w { font-family:'JetBrains Mono',monospace; color:var(--muted); width:135px; text-align:right; }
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
.risk div { border:1px solid var(--line); border-left:4px solid var(--down); border-radius:10px; padding:12px 14px; background:var(--panel); }
.risk div.ok { border-left-color: var(--muted); }
.risk b { font-family:'JetBrains Mono',monospace; letter-spacing:.06em; }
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


def chart_layout(fig, title, height=380, x_title=None, y_title=None, legend=True):
    # The title is drawn above the chart by show(), so a wrapped legend never runs into it.
    fig.update_layout(
        meta={"title": title},
        height=height, margin=dict(l=10, r=10, t=10, b=10),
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
    if k == "rent":
        return f"${v:,.0f} a month"
    if k == "jobs":
        return f"{v:+.1f}%"
    if k == "weather":
        return f"{int(v)} of 12 months"
    if k == "edu":
        return f"{v:.1f}%"
    if k == "culture":
        return f"{v:.1f} per 10,000"
    if k == "family":
        return f"{v:,.0f} miles"
    return str(v)


# ----------------------------------------------------------------------------- intro
if "stage" not in ss:
    ss.stage = "intro"

if ss.stage == "intro":
    masthead("Answer a short investor-style questionnaire, and we will rank every US county by how well it fits you.")
    st.write("")
    c1, c2, c3 = st.columns(3)
    for col, (k, t, d) in zip((c1, c2, c3), [
        ("01", "Fill out your profile", "Tell us where family lives, what weather you like, then make a few quick trades between two lifestyles."),
        ("02", "Get your allocation", "Your answers become weights, one per factor. You can rebalance them any time."),
        ("03", "Read the market", "See your top counties, a map, a head-to-head comparison, and whether rent fits your paycheck.")]):
        col.html(f'<div class="card"><div class="rk">STEP {k}</div><div class="nm">{t}</div><div class="ln">{d}</div></div>')
    st.write("")
    st.button("Open my account  →", type="primary", on_click=start_quiz, key="start")
    st.html('<p class="fine">Six factors: rent, job outlook, comfortable weather, education, culture, and distance to '
            'family. Data from Zillow, USDA, NOAA, County Health Rankings, and the Census Bureau. Not investment advice: '
            'the trading-desk words are only a theme.</p>')
    st.stop()

# ----------------------------------------------------------------------------- quiz
if ss.stage == "quiz":
    masthead("Investor profile questionnaire. There are no wrong answers, only different portfolios.")
    n_f = 6 if (ss.family is not None or ss.step == "family") else 5
    total_q = max_questions(n_f)
    st.html(f'<div class="qbar"><span>QUESTION {ss.qn} OF UP TO {total_q}</span>'
            f'<span>{"KYC" if ss.step != "pair" else "TRADE TICKET"}</span></div>'
            f'<div class="progress"><div style="width:{min(100, 100 * (ss.qn - 1) / total_q):.0f}%"></div></div>')

    if ss.step == "family":
        st.html('<div class="qtitle">Know your customer: where does your family live?</div>')
        c1, c2 = st.columns(2)
        stt = c1.selectbox("State", STATES, index=None, placeholder="Pick a state", key="q_state")
        opts = counties[counties["USPS"] == stt].sort_values("NAME") if stt else counties.iloc[0:0]
        cty = c2.selectbox("County", opts["GEOID"].tolist(), index=None, placeholder="Pick a county",
                           format_func=lambda g: LABEL[g], key="q_county", disabled=stt is None)
        b1, b2 = st.columns(2)
        b1.button("This is where my family lives", type="primary", disabled=cty is None, width="stretch",
                  on_click=choose_family, args=(cty,), key="fam_yes")
        b2.button("Family isn't a factor for me", width="stretch", on_click=choose_family, args=(None,), key="fam_no")

    elif ss.step == "weather":
        st.html('<div class="qtitle">Set the thermostat. What does a comfortable month feel like?</div>')
        cols = st.columns(4)
        for col, (name, rng, lo, hi, icon) in zip(cols, WEATHER_CHOICES):
            col.button(f"{icon}  **{name}**\n\n{rng}", key=f"ticket_w{lo}", width="stretch", wrap=True,
                       on_click=choose_weather, args=(lo, hi))
        st.html('<p class="note">A month counts as comfortable when its average temperature over 2015 to 2024 falls in '
                'your range. You can fine-tune the range later.</p>')

    elif ss.step == "pair":
        other = ss.order[(ss.lo + ss.hi) // 2]
        texts = PAIRS[frozenset({ss.cur, other})]
        st.html(f'<div class="qtitle">{PAIR_PROMPTS[ss.qn % len(PAIR_PROMPTS)]}</div>')
        left, right = (ss.cur, other) if ss.flip else (other, ss.cur)
        c1, cm, c2 = st.columns([10, 1, 10])
        c1.button(texts[left], key=f"ticket_a{ss.qn}", width="stretch", wrap=True, on_click=answer, args=(left == ss.cur,))
        cm.html('<div class="vs">VS</div>')
        c2.button(texts[right], key=f"ticket_b{ss.qn}", width="stretch", wrap=True, on_click=answer, args=(right == ss.cur,))

    st.write("")
    st.button("← Back", on_click=go_back, disabled=not ss.hist, key="back")
    st.stop()

# ----------------------------------------------------------------------------- the visitor's settings
fam = ss.p_fam
lo, hi = ss.p_temp
weights = {k: int(ss.p_weights.get(k, 0)) for k in ORDER}
if fam is None:
    weights["family"] = 0
table = fit.build_table(counties, temps, lo, hi, fam)
used = [k for k in ORDER if weights[k] > 0]
total_w = sum(weights[k] for k in used)


def persona_key():
    qo = ss.get("quiz_order", ORDER)
    best = max(weights.values()) if weights else 0
    for k in qo + ORDER:
        if weights.get(k, 0) == best and best > 0:
            return k
    return "rent"


def allocation_html():
    rows = sorted(used, key=lambda k: -weights[k])
    items = "".join(
        f'<li><span class="sw" style="background:{COLORS[k]}"></span><span style="width:150px">{i}. {FACTORS[k]["name"]}</span>'
        f'<span class="bar"><div style="width:{100 * weights[k] / total_w:.0f}%;background:{COLORS[k]}"></div></span>'
        f'<span class="w">weight {weights[k]} · {100 * weights[k] / total_w:.0f}%</span></li>'
        for i, k in enumerate(rows, 1))
    left_out = [FACTORS[k]["name"] for k in ORDER if weights[k] == 0]
    extra = f'<p class="fine">Left out (weight 0): {", ".join(left_out)}.</p>' if left_out else ""
    return f'<ul class="alloc">{items}</ul>{extra}'


# ----------------------------------------------------------------------------- reveal
if ss.stage == "reveal":
    masthead("Your profile is in. Here is the portfolio your answers built.")
    pk = persona_key()
    name, blurb = PERSONAS[pk]
    st.html(f'<div class="persona" style="margin-top:14px"><div class="tag">YOUR INVESTOR PROFILE</div>'
            f'<div class="name">{name}</div><div>{blurb}</div>'
            f'<p class="note" style="margin-top:12px">Your factors in the order you ranked them. The top factor gets '
            f'the largest weight ({len(used)}), and each one below gets one less.</p>{allocation_html()}</div>')
    st.write("")
    st.button("Show my matches  →", type="primary", on_click=to_results, key="to_results")
    st.button("← Back", on_click=lambda: (go_back(), ss.update(stage="quiz")), key="back_reveal")
    st.stop()

# ----------------------------------------------------------------------------- results
if total_w == 0:
    masthead("Every weight is zero, so there is nothing to rank.")
    st.warning("Give at least one factor a weight above 0 in **Rebalance your portfolio** below.")
ranked, unranked = fit.score(table, weights) if total_w > 0 else (table.iloc[0:0], table)
N = len(ranked)

if total_w > 0:
    masthead(f"Fit scores for {N:,} counties, built from your answers. Rebalance below and the market reprices instantly.")
    quotes = []
    for _, r in ranked.head(15).iterrows():
        arrow, cls = ("▲", "up") if r["fit"] >= 50 else ("▼", "dn")
        quotes.append(f'<span class="q"><b>#{r["us_rank"]}</b> {html.escape(r["label"]).upper()} '
                      f'<span class="{cls}">{arrow} {r["fit"]:.1f}</span></span>')
    st.html(f'<div class="ticker"><div class="track">{"".join(quotes) * 2}</div></div>')

# profile + allocation
pk = persona_key()
pname, pblurb = PERSONAS[pk]
c1, c2 = st.columns([5, 7])
with c1:
    st.html(f'<div class="persona"><div class="tag">YOUR INVESTOR PROFILE</div><div class="name">{pname}</div>'
            f'<div>{pblurb}</div></div>')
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

with st.expander("⚖️  Rebalance your portfolio: change weights, comfortable temperatures, or family location"):
    st.caption("Each slider is a factor's weight, from 0 (leave it out) to 10. The fit score is the weighted average "
               "of the factor scores, so a factor's share of the score is its weight divided by the sum of the weights.")
    for k in ORDER:
        if f"wk_{k}" not in ss:
            ss[f"wk_{k}"] = ss.p_weights[k]
    if "wk_temp" not in ss:
        ss.wk_temp = ss.p_temp
    if "wk_fam" not in ss:
        ss.wk_fam = ss.p_fam
    cols = st.columns(3)
    for i, k in enumerate(ORDER):
        disabled = k == "family" and fam is None
        cols[i % 3].slider(f"{FACTORS[k]['name']} (better when {FACTORS[k]['better'] if k != 'weather' else 'more months'})",
                           0, 10, key=f"wk_{k}", disabled=disabled, on_change=sync_weight, args=(k,),
                           help="Pick a family county below to use this factor." if disabled else None)
    d1, d2 = st.columns(2)
    d1.slider("Comfortable range, average monthly temperature (°F)", 20, 100, key="wk_temp", on_change=sync_temp)
    d2.selectbox("Family's county (for the Family factor)", [None] + counties.sort_values(["USPS", "NAME"])["GEOID"].tolist(),
                 format_func=lambda g: "Family isn't a factor" if g is None else LABEL[g], key="wk_fam",
                 on_change=sync_fam)
    st.button("Retake the questionnaire", on_click=start_quiz, key="retake")

if total_w == 0:
    st.stop()

# ----------------------------------------------------------------------------- tabs
tab_names = ["📊 Ranking", "🗺️ Map", "⚖️ Compare two counties", "💵 Paycheck check", "📘 How this works"]
tabs = st.tabs(tab_names, key="tab", on_change="rerun")

top_n_options = [10, 15, 20, 50]


def strongest(r):
    return FACTORS[max(used, key=lambda k: r[f"pts_{k}"])]["name"].lower()


# ---------------- Ranking
with tabs[0]:
    if tabs[0].open:
        f1, f2, f3 = st.columns([3, 2, 1])
        region = f1.segmented_control("Region", REGIONS, default="All", key="region", required=True)
        st_opts = ["All states"] + sorted(counties.loc[counties["region"] == region, "USPS"].unique() if region != "All" else STATES)
        state = f2.selectbox("State", st_opts, key="state_filter")
        top_n = f3.selectbox("Show", top_n_options, index=0, key="top_n")
        view = ranked
        where = "in the US"
        if region != "All":
            view = view[view["region"] == region]
            where = f"in the {region}"
        if state != "All states":
            view = view[view["USPS"] == state]
            where = f"in {state}"
        view = view.reset_index(drop=True)
        if view.empty:
            st.info("No ranked county matches this filter. Rent, the factor with the fewest values, is missing for "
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
                extra = [fmt_value("rent", r["rent"]).replace(" a month", "/month") + " rent"]
                if fam is not None:
                    extra.append(f'{r["family_miles"]:,.0f} miles from family')
                extra.append(f"Strongest on {strongest(r)}")
                cards.append(f'<div class="card{" first" if i == 0 else ""}"><div class="rk">#{i + 1} {where.upper()} · US #{r["us_rank"]}</div>'
                             f'<div class="nm">{html.escape(r["label"])}</div>'
                             f'<div class="sc">{r["fit"]:.1f}<small> / 100 fit</small></div>'
                             + "".join(f'<div class="ln">{html.escape(e)}</div>' for e in extra) + '</div>')
            st.html(f'<div class="cards">{"".join(cards)}</div>')

            top = view.head(top_n)
            fig = go.Figure()
            for k in used:
                fig.add_bar(y=top["label"], x=top[f"pts_{k}"], orientation="h", name=FACTORS[k]["name"],
                            marker=dict(color=COLORS[k], line=dict(color="#0A1020", width=2)),
                            customdata=np.stack([top[f"score_{k}"], [weights[k]] * len(top)], axis=1),
                            hovertemplate=f"<b>%{{y}}</b><br>{FACTORS[k]['name']}: %{{x:.1f}} points<br>"
                                          "factor score %{customdata[0]:.1f} × weight %{customdata[1]} / "
                                          f"{total_w}<extra></extra>")
            fig.update_layout(barmode="stack", bargap=0.35)
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, 100])
            chart_layout(fig, f"What drives your top {len(top)}: fit score split into the points each factor adds",
                         height=max(320, 42 * len(top) + 110), x_title="Fit score points (0 to 100)")
            show(fig, "drivers")
            st.html('<p class="note">Each bar is one county. A segment is a factor\'s weight times the county\'s score on '
                    'that factor, divided by the sum of your weights, so the segments add up to the fit score.</p>')

            disp = pd.DataFrame({"Rank": range(1, len(top) + 1), "US rank": top["us_rank"].values,
                                 "County": top["label"].values, "Fit score (0-100)": top["fit"].round(1).values})
            col_names = {"rent": "Rent ($ a month)", "jobs": "Job growth 2018-23 (%)", "weather": "Comfortable months (of 12)",
                         "edu": "Some college, age 25-44 (%)", "culture": "Arts businesses per 10,000",
                         "family": "Miles from family"}
            for k in ORDER:
                if k == "family" and fam is None:
                    continue
                v = top[FACTORS[k]["column"]]
                disp[col_names[k]] = {"rent": pd.Series([f"${x:,.0f}" for x in v], index=v.index), "jobs": v.round(1), "weather": v,
                                      "edu": v.round(1), "culture": v.round(1), "family": v.round(0)}[k].values
            st.markdown(f"#### Your top {len(top)} counties {where}")
            st.dataframe(disp, hide_index=True, column_config={
                "Fit score (0-100)": st.column_config.ProgressColumn("Fit score (0-100)", min_value=0, max_value=100, format="%.1f"),
                "Rent ($ a month)": st.column_config.TextColumn(),
                "Miles from family": st.column_config.NumberColumn(format="localized"),
            })
            st.download_button("Download the full ranking (CSV)", ranked[["us_rank", "label", "GEOID", "fit"] +
                               [f"score_{k}" for k in used] + [FACTORS[k]["column"] for k in used]]
                               .rename(columns={"us_rank": "us_rank", "label": "county", "fit": "fit_score"})
                               .to_csv(index=False).encode(), "my_county_ranking.csv", "text/csv", key="dl")

        # risk disclosures
        st.markdown("#### Risk disclosures")
        r_items = []
        burden = ranked.dropna(subset=["median_income"])
        burden = burden[12 * burden["rent"] > 0.30 * burden["median_income"]] if "rent" in used else burden.iloc[0:0]
        if "rent" in used:
            worst = burden.assign(share=12 * burden["rent"] / burden["median_income"]).nlargest(3, "share")
            r_items.append(f'<div><b>MARGIN CALL: RENT BURDEN</b><br>In {len(burden):,} ranked counties, a year of rent is '
                           f'more than 30 percent of the median household income (2022). The heaviest: '
                           f'{", ".join(html.escape(x) for x in worst["label"])}.</div>')
        if "weather" in used:
            cold = (ranked["comfy_months"] <= 2).sum()
            r_items.append(f'<div><b>WEATHER RISK</b><br>{cold:,} ranked counties have two or fewer months in your '
                           f'comfortable range of {lo} to {hi}°F.</div>')
        if "family" in used:
            far = (ranked["family_miles"] > 1000).sum()
            r_items.append(f'<div><b>HOMESICKNESS RISK</b><br>{far:,} ranked counties are more than 1,000 miles from '
                           f'{html.escape(LABEL[fam])}.</div>')
        r_items.append(f'<div class="ok"><b>DELISTED: {len(unranked):,} COUNTIES NOT RANKED</b><br>They have no number for '
                       f'at least one factor you weighted, most often because Zillow publishes no rent for smaller counties.</div>')
        st.html(f'<div class="risk">{"".join(r_items)}</div>')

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
                           marker_line_width=0.2, marker_line_color="#0A1020",
                           text=[LABEL[g] for g in un_ids], hovertemplate="<b>%{text}</b><br>not ranked (missing data)<extra></extra>",
                           name="Not ranked")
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
        fig.update_layout(margin=dict(l=0, r=0, t=60, b=0))
        show(fig, "map")
        st.html(f'<p class="note">Brighter gold means a better fit for you. Stars mark your top three'
                + (", and the green diamond marks your family's county" if fam is not None else "")
                + f'. The {len(unranked):,} gray counties have no number for at least one factor you weighted. Outlines: '
                  'Census Bureau 2024 cartographic boundary file (1:20,000,000).</p>')

# ---------------- Compare
with tabs[2]:
    if tabs[2].open:
        all_ids = counties.sort_values(["USPS", "NAME"])["GEOID"].tolist()
        default_a = ranked.iloc[0]["GEOID"]
        default_b = fam if (fam is not None and fam != default_a) else (ranked.iloc[1]["GEOID"] if N > 1 else all_ids[0])
        c1, c2 = st.columns(2)
        a = c1.selectbox("First county", all_ids, index=all_ids.index(default_a), format_func=LABEL.get, key="cmp_a")
        b = c2.selectbox("Second county", all_ids, index=all_ids.index(default_b), format_func=LABEL.get, key="cmp_b")
        la, lb = LABEL[a], LABEL[b]
        facs = [k for k in ORDER if not (k == "family" and fam is None)]

        # percentile of each county among all counties with a value on that factor
        pct = {}
        for k in facs:
            col = FACTORS[k]["column"]
            vals = table[col].dropna()
            p = fit.percentile(vals, FACTORS[k]["better"])
            pct[k] = {g: (p[table.index[table["GEOID"] == g][0]] if table.loc[table["GEOID"] == g, col].notna().any() else np.nan)
                      for g in (a, b)}
        ra = table[table["GEOID"] == a].iloc[0]
        rb = table[table["GEOID"] == b].iloc[0]

        rows = []
        for k in facs:
            col = FACTORS[k]["column"]
            va, vb = ra[col], rb[col]
            if pd.isna(va) or pd.isna(vb) or va == vb:
                edge = "—"
            else:
                a_better = (va > vb) if FACTORS[k]["better"] == "higher" else (va < vb)
                edge = la if a_better else lb
            rows.append({"Factor": FACTORS[k]["name"], "Better when": FACTORS[k]["better"] if k != "weather" else "more months",
                         la: fmt_value(k, va), lb: fmt_value(k, vb), "Edge": edge,
                         "Your weight": weights[k]})
        st.dataframe(pd.DataFrame(rows), hide_index=True)

        fa = ranked.loc[ranked["GEOID"] == a]
        fb = ranked.loc[ranked["GEOID"] == b]
        m1, m2 = st.columns(2)
        for mcol, lab, fr in ((m1, la, fa), (m2, lb, fb)):
            if len(fr):
                mcol.metric(f"{lab}: fit score", f"{fr.iloc[0]['fit']:.1f} / 100", f"US rank {fr.iloc[0]['us_rank']:,} of {N:,}",
                            delta_color="off", delta_arrow="off")
            else:
                mcol.metric(f"{lab}: fit score", "not ranked", "missing a factor you weighted", delta_color="off", delta_arrow="off")

        g1, g2 = st.columns(2)
        with g1:
            names = [FACTORS[k]["name"] for k in facs]
            fig = go.Figure()
            for lab, g, colr in ((la, a, GOLD), (lb, b, VIOLET)):
                xs = [pct[k][g] for k in facs]
                fig.add_bar(y=names, x=xs, orientation="h", name=lab, marker_color=colr,
                            text=[("" if pd.isna(x) else f"{x:.0f}") for x in xs], textposition="outside",
                            textfont=dict(color=TEXT),
                            hovertemplate=f"<b>{html.escape(lab)}</b><br>%{{y}}: %{{x:.1f}}<extra></extra>")
            fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, barcornerradius=4)
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, 110], tickvals=[0, 25, 50, 75, 100])
            chart_layout(fig, "Who wins on each factor", height=420, x_title="Percentile score (100 is best)")
            show(fig, "cmp_pct")
            st.html('<p class="note">Each bar places a county among all US counties with data on that factor. Longer is '
                    'better, whatever the direction of the factor.</p>')
        with g2:
            fig = go.Figure()
            both = pd.concat([fa, fb])
            if len(both):
                for k in used:
                    fig.add_bar(y=both["label"], x=both[f"pts_{k}"], orientation="h", name=FACTORS[k]["name"],
                                marker=dict(color=COLORS[k], line=dict(color="#0A1020", width=2)),
                                hovertemplate=f"<b>%{{y}}</b><br>{FACTORS[k]['name']}: %{{x:.1f}} points<extra></extra>")
                fig.update_layout(barmode="stack", bargap=0.45)
                fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, 100])
            chart_layout(fig, "Fit score, factor by factor", height=420, x_title="Fit score points (0 to 100)")
            show(fig, "cmp_fit")
            st.html('<p class="note">Each bar is one county\'s fit score, split into the points each factor adds. A county '
                    'missing a number for one of your factors is not ranked and has no bar.</p>')

        g3, g4 = st.columns(2)
        with g3:
            months = [c for c in rent_hist.columns if c != "GEOID"]
            fig = go.Figure()
            for lab, g, colr in ((la, a, GOLD), (lb, b, VIOLET)):
                h = rent_hist[rent_hist["GEOID"] == g]
                if len(h):
                    fig.add_scatter(x=pd.to_datetime(months), y=h.iloc[0][months].astype(float), mode="lines", name=lab,
                                    line=dict(color=colr, width=2),
                                    hovertemplate=f"<b>{html.escape(lab)}</b><br>%{{x|%b %Y}}: $%{{y:,.0f}}<extra></extra>")
            chart_layout(fig, "Rent over time, January 2015 to September 2026", height=380,
                         y_title="Typical monthly rent (dollars)")
            fig.update_layout(hovermode="x unified")
            fig.update_yaxes(tickprefix="$", separatethousands=True)
            show(fig, "cmp_rent")
            st.html('<p class="note">Zillow Observed Rent Index, county file. A missing line means Zillow publishes no rent '
                    'for that county.</p>')
        with g4:
            mnames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            fig = go.Figure()
            fig.add_hrect(y0=lo, y1=hi, fillcolor="rgba(230,237,247,0.10)", line_width=0,
                          annotation_text=f"your comfortable range ({lo}-{hi}°F)", annotation_position="top left",
                          annotation_font_color=MUTED)
            for lab, g, colr in ((la, a, GOLD), (lb, b, VIOLET)):
                t = temps[temps["GEOID"] == g]
                if len(t):
                    fig.add_scatter(x=mnames, y=t.iloc[0][[f"tavg_{m:02d}" for m in range(1, 13)]].astype(float),
                                    mode="lines+markers", name=lab, line=dict(color=colr, width=2), marker=dict(size=8),
                                    hovertemplate=f"<b>{html.escape(lab)}</b><br>%{{x}}: %{{y:.1f}}°F<extra></extra>")
            chart_layout(fig, "A year of weather: average temperature by month, 2015-2024", height=380,
                         y_title="Average temperature (°F)")
            show(fig, "cmp_temp")
            st.html('<p class="note">NOAA nClimDiv county temperatures. Each point is a calendar month\'s average over '
                    '2015 to 2024; the shaded band is your comfortable range.</p>')

# ---------------- Paycheck check
with tabs[3]:
    if tabs[3].open:
        st.markdown("#### Can a finance salary carry the rent?")
        st.caption("Type the salary you expect. The usual budgeting rule of thumb keeps rent at or under 30 percent of "
                   "gross pay; move the slider if your rule is different.")
        p1, p2 = st.columns(2)
        salary = p1.number_input("Your expected annual salary, before taxes (dollars)", 20000, 500000, 65000, 1000,
                                 key="salary")
        share = p2.slider("Most you would spend on rent (% of gross pay)", 15, 50, 30, key="share")
        budget = salary * share / 100 / 12
        if True:
            with_rent = ranked.dropna(subset=["rent"]) if "rent" in used else table.dropna(subset=["rent"])
            ok = with_rent[with_rent["rent"] <= budget]
            k1, k2, k3 = st.columns(3)
            k1.metric("Your rent budget", f"${budget:,.0f} a month")
            k2.metric("Counties within budget", f"{len(ok):,} of {len(with_rent):,}",
                      "ranked counties with a rent" if "rent" in used else "counties with a Zillow rent", delta_color="off", delta_arrow="off")
            if N and not pd.isna(ranked.iloc[0]["rent"]):
                k3.metric(f"Your #1 match: {ranked.iloc[0]['label']}",
                          f"{100 * 12 * ranked.iloc[0]['rent'] / salary:.0f}% of pay",
                          f"${ranked.iloc[0]['rent']:,.0f} a month", delta_color="off", delta_arrow="off")
            fig = go.Figure()
            bins = dict(start=0, end=float(np.ceil(with_rent["rent"].max() / 100) * 100), size=100)
            fig.add_histogram(x=with_rent.loc[with_rent["rent"] <= budget, "rent"], xbins=bins, name="Within budget",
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
                st.html(f'<p class="note">{off} {"county" if off == 1 else "counties"} with a rent above ${cap:,.0f} '
                        'a month sit off the right edge of the chart but are counted above.</p>')
            st.markdown("#### Your best matches that fit the budget")
            okr = ranked.dropna(subset=["rent"])
            okr = okr[okr["rent"] <= budget].head(10)
            if okr.empty:
                st.info("None of your ranked counties has a typical rent within this budget.")
            else:
                st.dataframe(pd.DataFrame({
                    "US rank": okr["us_rank"].values, "County": okr["label"].values,
                    "Fit score (0-100)": okr["fit"].round(1).values, "Rent ($ a month)": [f"${v:,.0f}" for v in okr["rent"]],
                    "Rent as % of your pay": (100 * 12 * okr["rent"] / salary).round(1).values,
                    "Left after rent ($ a month, before taxes)": [f"${v:,.0f}" for v in salary / 12 - okr["rent"]]}),
                    hide_index=True, column_config={
                        "Fit score (0-100)": st.column_config.NumberColumn(format="%.1f"),
                        "Rent as % of your pay": st.column_config.NumberColumn(format="%.1f%%")})
            st.html('<p class="fine">Rent is Zillow\'s typical asking rent for the whole county in September 2026, not a '
                    'quote for a particular apartment. Pay is before taxes; take-home pay is lower.</p>')

# ---------------- How this works
with tabs[4]:
    if tabs[4].open:
        n_all = len(counties)
        cov = {"rent": counties["rent"].notna().sum(), "jobs": counties["job_growth"].notna().sum(),
               "weather": len(temps), "edu": counties["some_college"].notna().sum(),
               "culture": counties["arts_per_10k"].notna().sum(), "family": counties["lat"].notna().sum()}
        st.markdown("### How this works")
        st.markdown(f"One row is one US county or county equivalent, **{n_all:,} in all**, from the Census Bureau's 2025 "
                    "county gazetteer. Each factor below is one column of that table, joined to it by the five-digit "
                    "county code (FIPS), kept as text so a code such as 05007 keeps its leading zero.")
        st.markdown("#### The six factors")
        st.dataframe(pd.DataFrame([{"Factor": FACTORS[k]["name"], "What it measures": FACTORS[k]["measures"],
                                    "Unit": FACTORS[k]["unit"],
                                    "Better when": FACTORS[k]["better"] if k != "weather" else "more months",
                                    "Source": FACTORS[k]["source"], "Date": FACTORS[k]["date"],
                                    f"Counties with a value (of {n_all:,})": int(cov[k])} for k in ORDER]),
                     hide_index=True)
        fig = go.Figure(go.Bar(y=[FACTORS[k]["name"] for k in ORDER], x=[cov[k] for k in ORDER], orientation="h",
                               marker_color=[COLORS[k] for k in ORDER], text=[f"{cov[k]:,}" for k in ORDER],
                               textposition="outside", textfont=dict(color=TEXT),
                               hovertemplate="%{y}: %{x:,} counties<extra></extra>"))
        fig.update_layout(barcornerradius=4, bargap=0.35)
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[0, n_all * 1.12])
        chart_layout(fig, f"Counties with a value in each factor, out of {n_all:,}", height=300,
                     x_title="Number of counties", legend=False)
        show(fig, "coverage")

        st.markdown("#### How the questionnaire becomes weights")
        st.markdown(
            "The first two questions set your family's county and your comfortable temperature range; they are "
            "settings, not weights. Each trade-ticket question after that pits two factors against each other. "
            "The site slides one factor at a time into a ranked list, the way you would slide a card into a sorted "
            "hand: each question compares the new factor with the one in the middle of the part of the list it could "
            "still go into (binary insertion). Six factors take 8 to 11 questions, five take 6 to 8. The order of the "
            "factors and the side of each answer are random.\n\n"
            "Your top factor gets a weight equal to the number of factors (6, or 5 when family is left out), the next "
            "one gets one less, and the last gets 1. **Rebalance your portfolio** lets you set any weight from 0 to 10; "
            "a weight of 0 leaves the factor out. The allocation box at the top of the page always shows the weights "
            "the ranking is using right now.")

        st.markdown("#### How the fit score is computed")
        st.markdown(
            "1. **Drop incomplete counties.** A county with no number for any factor whose weight is above 0 is not "
            "ranked.\n"
            "2. **Score each factor from 0 to 100.** Among the remaining counties, a county's score on a factor is the "
            "percent of counties whose value is as bad as or worse than its own. When higher is better that is the "
            "share with a value at or below the county's; when lower is better, the share at or above it. The best "
            "county scores 100, and tied counties share a score.\n"
            "3. **Average with your weights.** The fit score is the weighted average of the factor scores:\n\n"
            "    fit score = (w₁ × score₁ + w₂ × score₂ + …) ÷ (w₁ + w₂ + …)\n\n"
            "4. **Rank.** Counties are sorted by fit score, highest first. The region and state filters on the Ranking "
            "tab narrow the list without changing any score: each county keeps the score it earns against every "
            "ranked county in the country, and the US rank column keeps its national rank.")
        best = ranked.iloc[0]
        ex = pd.DataFrame([{"Factor": FACTORS[k]["name"], "Value": fmt_value(k, best[FACTORS[k]["column"]]),
                            "Score (0-100)": round(best[f"score_{k}"], 1), "Weight": weights[k],
                            "Weight × score": round(weights[k] * best[f"score_{k}"], 1)} for k in used])
        st.markdown(f"**Worked example with your weights: {best['label']}**, your number 1.")
        st.dataframe(ex, hide_index=True)
        st.markdown(f"Fit score = {ex['Weight × score'].sum():,.1f} ÷ {total_w} = **{best['fit']:.1f}**, "
                    f"the best of {N:,} ranked counties. (The sum uses unrounded scores.)")

        bt = counties[counties["GEOID"] == "05007"].iloc[0]
        zero_arts = int((counties["arts_est_raw"].isna() & counties["arts_estab"].notna()).sum())
        st.markdown("#### How the data were combined")
        st.markdown(
            "Every file was downloaded from its publisher, saved unchanged with the date of the pull, and logged with "
            "its URL, size, and SHA-256 hash. A script (scripts/build_site_data.py in the repository) cleans each file "
            "and left-joins it onto the county list, so all counties stay in the table:\n\n"
            f"- **Zillow rent**: county code built from the state and county codes; {cov['rent']:,} counties matched. "
            "Zillow still lists Connecticut's eight old counties, which the 2025 county list replaced with nine "
            "planning regions, so those eight rows found no match.\n"
            "- **USDA employment**: national and state rows removed first; percent change computed from employed "
            "residents in 2018 and 2023.\n"
            "- **County Health Rankings**: the file's second header row (variable codes) and the state rows removed; "
            "the share is multiplied by 100.\n"
            "- **County Business Patterns**: the rows for industry 71 (arts, entertainment, and recreation) kept; a "
            "county in the file with no row for industry 71 counts 0 businesses; divided by the 2024 population.\n"
            "- **NOAA temperatures**: NOAA numbers the states alphabetically (Arkansas is 03), so each NOAA state number "
            "was translated to the Census state code (Arkansas is 05) by state name before the join. The ten years "
            "2015 to 2024 were averaged into one value per county per calendar month.\n"
            "- **Distance**: computed on the fly from county center points with the haversine formula "
            "(Earth radius 3,958.8 miles).\n\n"
            f"Check county: {bt['label']} has a typical rent of ${bt['rent']:,.0f} a month, employed residents went "
            f"from {bt['Employed_2018']:,.0f} in 2018 to {bt['Employed_2023']:,.0f} in 2023 ({bt['job_growth']:+.1f} "
            f"percent), {bt['some_college']:.1f} percent of adults aged 25 to 44 have some college, and it has "
            f"{bt['arts_estab']:.0f} arts businesses for {bt['POPESTIMATE2024']:,.0f} residents "
            f"({bt['arts_per_10k']:.1f} per 10,000).")

        st.markdown("#### Caveats")
        ct_un = counties[(counties["USPS"] == "CT")]
        st.markdown(
            f"- Zillow publishes a rent for {cov['rent']:,} of the {n_all:,} counties, mostly the larger rental markets, "
            "so any ranking that uses rent covers those counties only. Set the rent weight to 0 to rank more counties.\n"
            f"- Connecticut's {len(ct_un)} planning regions have no rent, no job outlook, and no weather here, because "
            "Zillow, USDA, and NOAA still report Connecticut's old counties. They are ranked only when none of those "
            "three factors is used.\n"
            "- Washington, DC and Lexington city, VA have no NOAA county temperatures; Puerto Rico's 78 municipios have "
            "no data for most factors; a few very small counties (such as Kalawao County, HI) have other blanks.\n"
            "- Job outlook counts employed residents where they live, not jobs where they are located, and 2018 to 2023 "
            "spans the pandemic.\n"
            "- Culture counts businesses, not their size, so a small county with a few golf courses or campgrounds can "
            f"score high per 10,000 residents. {zero_arts:,} counties have no arts business with paid employees and count 0.\n"
            "- A comfortable month is judged by its average temperature, which hides hot afternoons and cold nights.\n"
            "- Education is a five-year survey estimate (2019 to 2023) with a margin of error, larger in small counties.\n"
            "- Distance to family is a straight line between county center points, not driving miles.\n"
            "- Scores are relative. They depend on which counties are ranked, so changing which factors you use can "
            "move a county's score on the factors you kept.\n"
            "- The rent-burden warning compares rent with each county's median household income (Census SAIPE 2022, "
            "via USDA), not with a finance salary. The Paycheck check tab uses the salary you type.\n"
            "- The files cover different dates, from 2018 to September 2026.\n"
            "- The investing words (portfolio, allocation, margin call) are a theme, not financial advice. The ticker, "
            "bell sound, and design are original to this site.")

st.html('<p class="fine" style="margin-top:28px;text-align:center">The Relocation Terminal · Data: Zillow, USDA ERS, '
        'NOAA NCEI, County Health Rankings &amp; Roadmaps, U.S. Census Bureau · Built with Streamlit for FINN 43203</p>')
