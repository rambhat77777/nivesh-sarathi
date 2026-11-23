"""
Nivesh Sarathi AI - Streamlit dashboard (educational prototype, ICAI AICA Level 2 capstone).
Run locally:   streamlit run app.py
"""
import json
import os

import pandas as pd
import streamlit as st

try:
    import altair as alt          # ships with Streamlit
except ImportError:               # fallback to built-in charts
    alt = None

from data import load_sample, load_live, FUNDAMENTAL_COLUMNS
from explain import explain_stock, answer_question
from portfolio import build_portfolio, deployment_plan
from profiler import (Investor, profile_investor, HORIZONS, FALL_REACTIONS,
                      EXPERIENCE, GOALS)
from risk import risk_metrics, monte_carlo, backtest
from scoring import run_screen, GURUS, PROFILE_WEIGHTS

st.set_page_config(page_title="Nivesh Sarathi AI", page_icon="📈", layout="wide")

NAVY, BLUE, SKY, GOLD, GREEN, RED = "#0B1F4B", "#1E40AF", "#38BDF8", "#F59E0B", "#10B981", "#EF4444"
PALETTE = ["#1E40AF", "#2563EB", "#3B82F6", "#60A5FA", "#93C5FD", "#0EA5E9", "#38BDF8",
           "#7DD3FC", "#6366F1", "#818CF8", "#A5B4FC", "#14B8A6", "#5EEAD4"]

# ------------------------------------------------------------------ styling
st.markdown(f"""
<style>
.block-container {{padding-top: 1.2rem; padding-bottom: 1rem; max-width: 1400px;}}
[data-testid="stSidebar"] {{background: linear-gradient(180deg, #EFF6FF 0%, #DBEAFE 100%);}}
[data-testid="stSidebar"] h2 {{color: {NAVY};}}
.stButton > button, [data-testid="stFormSubmitButton"] button {{
    background: linear-gradient(90deg, {BLUE}, #3B82F6); color: white; border: 0;
    font-weight: 600; width: 100%; padding: 0.6rem; border-radius: 10px;}}
.hero {{background: linear-gradient(120deg, {NAVY} 0%, {BLUE} 55%, {SKY} 100%);
    border-radius: 18px; padding: 22px 28px; color: white; margin-bottom: 10px;
    box-shadow: 0 6px 20px rgba(30,64,175,.25);}}
.hero h1 {{color: white; margin: 0; font-size: 2.1rem; letter-spacing: .5px;}}
.hero .tag {{font-size: 1.05rem; opacity: .92; margin-top: 2px;}}
.hero .pill {{display: inline-block; background: rgba(255,255,255,.18); border-radius: 999px;
    padding: 3px 12px; margin: 10px 8px 0 0; font-size: .85rem;}}
.disc {{font-size: .78rem; color: #64748B; margin: -2px 0 12px 4px;}}
.kpis {{display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 14px;}}
.kpi {{background: white; border-radius: 14px; padding: 14px 16px; border-top: 5px solid {BLUE};
    box-shadow: 0 2px 10px rgba(15,23,42,.08);}}
.kpi .lbl {{font-size: .78rem; color: #64748B; text-transform: uppercase; letter-spacing: .6px;}}
.kpi .val {{font-size: 1.55rem; font-weight: 700; color: {NAVY}; margin-top: 2px; line-height: 1.2;}}
.kpi .sub {{font-size: .8rem; color: #475569; margin-top: 2px;}}
.card-title {{font-weight: 700; color: {NAVY}; font-size: 1.05rem; margin: 4px 0 6px 0;
    border-left: 5px solid {BLUE}; padding-left: 10px;}}
.pick {{background: linear-gradient(160deg, #EFF6FF, #FFFFFF); border: 1px solid #BFDBFE;
    border-radius: 14px; padding: 14px; height: 100%;}}
.pick .nm {{font-weight: 700; color: {NAVY}; font-size: .98rem;}}
.pick .sc {{float: right; background: {BLUE}; color: white; border-radius: 999px;
    padding: 2px 10px; font-weight: 700; font-size: .85rem;}}
.pick .meta {{color: #475569; font-size: .8rem; margin: 4px 0 6px 0;}}
.pick ul {{margin: 0; padding-left: 18px; font-size: .85rem; color: #1E293B;}}
.recon {{background: #F0F9FF; border: 1px dashed {SKY}; border-radius: 10px; padding: 8px 12px;
    font-size: .88rem; color: {NAVY}; margin-top: 6px;}}
.plan {{background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 14px; padding: 14px;
    font-size: .88rem; color: #78350F; height: 100%;}}
.stTabs [data-baseweb="tab"] {{font-weight: 600;}}
.stTabs [aria-selected="true"] {{color: {BLUE} !important;}}
</style>
""", unsafe_allow_html=True)

for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "GEMINI_MODEL", "GROQ_MODEL"):
    try:
        if k in st.secrets and not os.getenv(k):
            os.environ[k] = st.secrets[k]
    except Exception:
        pass


def inr(x):
    """Indian digit grouping: 12,34,567."""
    x = int(round(x))
    s, neg = str(abs(x)), x < 0
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-₹" if neg else "₹") + s


def lakh(x):
    return f"₹{x / 1e5:,.1f} L" if abs(x) < 1e7 else f"₹{x / 1e7:,.2f} Cr"


def chart(build, fallback):
    """Draw an Altair chart; if anything fails, use a built-in Streamlit chart."""
    try:
        if alt is None:
            raise RuntimeError
        st.altair_chart(build(), use_container_width=True)
    except Exception:
        fallback()


def strengths(row):
    s = []
    if row["roe_avg10"] >= 18:
        s.append(f"ROE {row['roe_avg10']:.0f}% (10-yr avg)")
    if row["debt_equity"] <= 0.3:
        s.append(f"Low debt (D/E {row['debt_equity']:.2f})")
    if row["eps_cagr5"] >= 15:
        s.append(f"EPS growth {row['eps_cagr5']:.0f}% a year")
    if row["pe"] < row["pe_5y_avg"]:
        s.append(f"P/E {row['pe']:.0f} below 5-yr avg {row['pe_5y_avg']:.0f}")
    if row["piotroski"] >= 7:
        s.append(f"Piotroski {row['piotroski']}/9")
    return s[:3] or ["Balanced scores across guru models"]


@st.cache_data
def get_data(source, uploaded_bytes=None):
    if source.startswith("Live") and uploaded_bytes:
        import io
        return load_live(io.BytesIO(uploaded_bytes))
    return load_sample()


# ------------------------------------------------------------------ sidebar: Golden Eight
with st.sidebar:
    st.header("🧭 Tell us about you")
    with st.form("investor"):
        age = st.number_input("1. Age", 18, 90, 38)
        lump = st.number_input("2a. Amount to invest now (₹)", 0, 100_000_000, 500_000, step=10_000)
        monthly = st.number_input("2b. Monthly investment (₹)", 0, 10_000_000, 15_000, step=1_000)
        horizon = st.selectbox("3. Investment horizon", list(HORIZONS), index=2)
        goal = st.selectbox("4. Main goal", GOALS)
        fall = st.radio("5. If your portfolio fell 20% in a month, you would...",
                        list(FALL_REACTIONS), index=2)
        efund = st.checkbox("6. I have an emergency fund (6 months of expenses)", value=True)
        exp = st.selectbox("7. Investing experience", list(EXPERIENCE), index=1)
        res = st.selectbox("8. Residency", ["Resident Indian", "NRI"])
        with st.expander("Optional preferences"):
            excl = st.multiselect("Sectors to avoid", ["Banking", "IT Services", "FMCG", "Pharma",
                                                       "Auto", "Capital Goods", "Chemicals",
                                                       "Energy", "Metals", "Consumer Durables",
                                                       "Telecom", "Realty"])
        submitted = st.form_submit_button("🚀 Build my portfolio")

    with st.expander("⚙️ Market & data settings"):
        market_pe = st.number_input("Nifty 50 P/E today (enter current value)", 5.0, 60.0, 22.0)
        market_pe_avg = st.number_input("Nifty 50 long-term average P/E", 5.0, 60.0, 20.0)
        source = st.radio("Data source", ["Sample (synthetic, offline)",
                                          "Live (yfinance + my fundamentals CSV)"])
        upload = None
        if source.startswith("Live"):
            upload = st.file_uploader("Fundamentals CSV", type="csv")
        use_llm = st.toggle("AI explanations (free Gemini/Groq key)",
                            value=bool(os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY")))

# ------------------------------------------------------------------ hero
data_pill = "Sample data (synthetic)" if source.startswith("Sample") else "Live NSE data"
st.markdown(f"""
<div class="hero">
  <h1>📈 Nivesh Sarathi AI</h1>
  <div class="tag">Invest like the legends. Decide with clarity. Grow with confidence.</div>
  <span class="pill">9 guru models</span><span class="pill">Forensic red-flag gates</span>
  <span class="pill">Explainable AI</span><span class="pill">{data_pill}</span>
</div>
<div class="disc">⚠️ Educational prototype for the ICAI AICA Level 2 capstone. Not investment advice.
Investments are subject to market risk; past performance does not indicate future results.</div>
""", unsafe_allow_html=True)

if not submitted and "ran" not in st.session_state:
    st.info("👈 Answer the eight questions on the left and press **Build my portfolio**.")
    st.stop()
st.session_state["ran"] = True

# ------------------------------------------------------------------ run the engine
investor = Investor(age, lump, monthly, horizon, goal, fall, efund, exp, res, excl)
prof = profile_investor(investor)
fund, prices, idx = get_data(source, upload.getvalue() if upload else None)

for w in prof.warnings:
    st.warning(w)
if not prof.suitable:
    st.error("Suitability gate: direct stocks are not suitable for you right now.")
    if not st.checkbox("Show the portfolio anyway (educational view)"):
        st.stop()

ranked, rejected = run_screen(fund, prices, idx, prof.risk_profile, excl)
picks, core = build_portfolio(ranked, prof, lump)
equity_amt = lump - core
stock_invested = float(picks["invested"].sum())
cash_left = equity_amt - stock_invested

# Whole-portfolio weights: stocks + index-fund core
total_w = {t: w * (1 - prof.core_index_share) for t, w in zip(picks["ticker"], picks["weight"])}
total_w[idx] = prof.core_index_share
rm = risk_metrics(prices, total_w, idx, lump)
mc, mu, sigma = monte_carlo(prices, total_w, lump, monthly, prof.horizon_years)
curve, yearly, bt = backtest(prices, total_w, idx)
avg_score = float((picks["weight"] * picks["composite"]).sum())
end = mc.iloc[-1]

# ------------------------------------------------------------------ KPI strip
kpis = [
    ("Risk profile", prof.risk_profile, f"{prof.horizon_years}-year horizon · {res}"),
    ("Invest now", inr(lump), f"+ {inr(monthly)} every month"),
    (f"Likely value in {prof.horizon_years} yrs", lakh(end['Likely (median)']),
     f"Range {lakh(end['Pessimistic (10th pct)'])} – {lakh(end['Optimistic (90th pct)'])}"),
    ("Bad-year risk (1 in 20)", inr(rm["1-yr VaR 95% (Rs)"]),
     f"Worst historical fall {rm['Max drawdown']:.0%}"),
    ("5-yr backtest CAGR", f"{bt.loc['Portfolio', 'CAGR']:.1%}",
     f"vs index {bt.loc['Index', 'CAGR']:.1%}"),
    ("Portfolio quality", f"{avg_score:.0f}/100", f"{len(picks)} stocks · {len(ranked)} passed screen"),
]
colors = [BLUE, "#2563EB", GREEN, RED, GOLD, "#6366F1"]
st.markdown('<div class="kpis">' + "".join(
    f'<div class="kpi" style="border-top-color:{c}"><div class="lbl">{l}</div>'
    f'<div class="val">{v}</div><div class="sub">{s}</div></div>'
    for (l, v, s), c in zip(kpis, colors)) + "</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ row 1: table + donut
left, right = st.columns([3, 2], gap="medium")
with left:
    st.markdown('<div class="card-title">Your portfolio — what to buy and how much</div>',
                unsafe_allow_html=True)
    tbl = pd.DataFrame({
        "Company": picks["name"], "Sector": picks["sector"], "Size": picks["cap_bucket"],
        "Score": picks["composite"], "Price ₹": picks["price"], "Shares": picks["shares"],
        "Invested ₹": picks["invested"],
    })
    extra = pd.DataFrame([
        {"Company": "Nifty 50 index fund (core)", "Sector": "Index fund", "Size": "—",
         "Score": None, "Price ₹": None, "Shares": None, "Invested ₹": core},
        {"Company": "Cash left (whole-share rounding)", "Sector": "Cash", "Size": "—",
         "Score": None, "Price ₹": None, "Shares": None, "Invested ₹": cash_left},
    ])
    tbl = pd.concat([tbl, extra], ignore_index=True)
    tbl["% of total"] = tbl["Invested ₹"] / lump if lump else 0
    total = {"Company": "TOTAL", "Sector": "", "Size": "", "Score": None, "Price ₹": None,
             "Shares": tbl["Shares"].sum(), "Invested ₹": tbl["Invested ₹"].sum(),
             "% of total": tbl["% of total"].sum()}
    tbl = pd.concat([tbl, pd.DataFrame([total])], ignore_index=True)
    for col in ("Score", "Price ₹", "Shares", "Invested ₹", "% of total"):
        tbl[col] = pd.to_numeric(tbl[col], errors="coerce")

    def highlight(r):
        if r["Company"] == "TOTAL":
            return [f"background-color:{BLUE}; color:white; font-weight:700"] * len(r)
        if r["Sector"] in ("Index fund", "Cash"):
            return ["background-color:#F0F9FF; font-style:italic"] * len(r)
        return [""] * len(r)

    styled = (tbl.style.apply(highlight, axis=1)
              .bar(subset=["Score"], color="#93C5FD", vmin=0, vmax=100)
              .format({"Score": "{:.0f}", "Price ₹": "{:,.1f}", "Shares": "{:,.0f}",
                       "Invested ₹": lambda v: inr(v), "% of total": "{:.1%}"}, na_rep=""))
    st.dataframe(styled, use_container_width=True, hide_index=True,
                 height=min(38 * (len(tbl) + 1), 560))
    st.markdown(
        f'<div class="recon">✅ <b>Reconciliation:</b> Stocks {inr(stock_invested)} + Index fund '
        f'{inr(core)} + Cash {inr(cash_left)} = <b>{inr(stock_invested + core + cash_left)}</b> '
        f'(amount entered {inr(lump)})</div>', unsafe_allow_html=True)

with right:
    st.markdown('<div class="card-title">Where your money goes</div>', unsafe_allow_html=True)
    alloc = picks.groupby("sector")["invested"].sum()
    alloc["Nifty index fund"] = core
    alloc = alloc.sort_values(ascending=False).reset_index()
    alloc.columns = ["Label", "Amount"]
    alloc["Share"] = alloc["Amount"] / alloc["Amount"].sum()

    def donut():
        base = alt.Chart(alloc).encode(
            theta=alt.Theta("Amount:Q", stack=True),
            color=alt.Color("Label:N", sort=alloc["Label"].tolist(),
                            scale=alt.Scale(range=PALETTE),
                            legend=alt.Legend(title=None, orient="right", labelFontSize=12)),
            tooltip=[alt.Tooltip("Label:N", title="Bucket"),
                     alt.Tooltip("Amount:Q", title="₹", format=",.0f"),
                     alt.Tooltip("Share:Q", title="Share", format=".1%")])
        arc = base.mark_arc(innerRadius=75, outerRadius=140, cornerRadius=4, stroke="white")
        centre = alt.Chart(pd.DataFrame({"t": [lakh(lump)]})).mark_text(
            fontSize=22, fontWeight="bold", color=NAVY).encode(text="t:N")
        return alt.layer(arc, centre).properties(height=330)

    chart(donut, lambda: st.bar_chart(alloc.set_index("Label")["Amount"], color=BLUE))
    top_sector = alloc.iloc[0]
    st.caption(f"Largest bucket: {top_sector['Label']} ({top_sector['Share']:.0%}). "
               f"Caps: 10% per stock, 25% per sector.")

# ------------------------------------------------------------------ row 2: projection + backtest
c1, c2 = st.columns(2, gap="medium")
with c1:
    st.markdown(f'<div class="card-title">Wealth projection — {prof.horizon_years} years '
                f'(5,000 simulations)</div>', unsafe_allow_html=True)
    proj = pd.DataFrame({"Year": range(1, len(mc) + 1), "Invested": mc["Amount invested"].values,
                         "Low": mc["Pessimistic (10th pct)"].values,
                         "Likely": mc["Likely (median)"].values,
                         "High": mc["Optimistic (90th pct)"].values})

    def projection():
        lakh_axis = alt.Axis(labelExpr="format(datum.value / 100000, ',.0f') + ' L'",
                             title="Portfolio value (₹ lakh)")
        x = alt.X("Year:O", title="Year", axis=alt.Axis(labelAngle=0))
        band = alt.Chart(proj).mark_area(opacity=0.25, color="#60A5FA").encode(
            x=x, y=alt.Y("Low:Q", axis=lakh_axis), y2="High:Q")
        likely = alt.Chart(proj).mark_line(color=BLUE, strokeWidth=3, point=True).encode(
            x=x, y="Likely:Q",
            tooltip=[alt.Tooltip("Year:O"), alt.Tooltip("Invested:Q", format=",.0f"),
                     alt.Tooltip("Low:Q", title="Pessimistic", format=",.0f"),
                     alt.Tooltip("Likely:Q", format=",.0f"),
                     alt.Tooltip("High:Q", title="Optimistic", format=",.0f")])
        inv = alt.Chart(proj).mark_line(color=GOLD, strokeDash=[6, 4], strokeWidth=2).encode(
            x=x, y="Invested:Q")
        return (band + likely + inv).properties(height=300)

    chart(projection, lambda: st.line_chart(proj.set_index("Year")))
    st.caption("Blue line = likely value · shaded band = pessimistic to optimistic range · "
               "gold dashed = money you put in. Simulated, not promised.")

with c2:
    st.markdown('<div class="card-title">5-year backtest — your portfolio vs Nifty</div>',
                unsafe_allow_html=True)
    wk = curve.resample("W").last().reset_index()
    wk.columns = ["Date", "Your portfolio", "Nifty"]
    long = wk.melt("Date", var_name="Series", value_name="Value")

    def backtest_chart():
        return alt.Chart(long).mark_line(strokeWidth=2.5).encode(
            x=alt.X("Date:T", title=None),
            y=alt.Y("Value:Q", title="Growth of ₹100", scale=alt.Scale(zero=False)),
            color=alt.Color("Series:N", scale=alt.Scale(domain=["Your portfolio", "Nifty"],
                                                        range=[BLUE, GOLD]),
                            legend=alt.Legend(title=None, orient="top-left")),
            tooltip=["Date:T", "Series:N", alt.Tooltip("Value:Q", format=".0f")],
        ).properties(height=300)

    chart(backtest_chart, lambda: st.line_chart(wk.set_index("Date"), color=[BLUE, GOLD]))
    st.caption(f"Portfolio CAGR {bt.loc['Portfolio', 'CAGR']:.1%} vs index "
               f"{bt.loc['Index', 'CAGR']:.1%} · max fall {bt.loc['Portfolio', 'Max drawdown']:.0%}. "
               "Uses today's picks on past prices (look-ahead bias).")

# ------------------------------------------------------------------ row 3: top picks + plan
view, ratio, sched, entry = deployment_plan(picks, equity_amt, monthly, market_pe, market_pe_avg)
p_cols = st.columns([1, 1, 1, 1.15], gap="medium")
for col, (_, r) in zip(p_cols[:3], picks.head(3).iterrows()):
    with col:
        items = "".join(f"<li>{s}</li>" for s in strengths(r))
        st.markdown(f"""
        <div class="pick"><span class="sc">{r['composite']:.0f}</span>
        <div class="nm">⭐ {r['name']}</div>
        <div class="meta">{r['sector']} · {r['cap_bucket']} cap · {inr(r['invested'])}
        ({r['shares']:,} shares)</div><ul>{items}</ul></div>""", unsafe_allow_html=True)
with p_cols[3]:
    first = sched.iloc[0]
    st.markdown(f"""
    <div class="plan"><b>🗓️ Deployment plan</b><br>{view}<br><br>
    <b>{len(sched)} instalments</b> of {inr(first['lump_sum_tranche'])} from {first['month']},
    plus SIP {inr(monthly)}/month split across the portfolio.<br>
    Market P/E is <b>{ratio:.2f}×</b> its long-term average.</div>""", unsafe_allow_html=True)

st.write("")

# ------------------------------------------------------------------ deep-dive tabs
tabs = st.tabs(["🔍 Why each stock", "🗓️ Deployment detail", "⚠️ Risk detail", "🧪 Screener",
                "💬 Ask Sarathi"])

with tabs[0]:
    for _, row in picks.iterrows():
        with st.expander(f"{row['name']} — score {row['composite']:.0f}/100"):
            a, b = st.columns([3, 2])
            with a:
                st.markdown(explain_stock(row, prof.risk_profile, use_llm))
            with b:
                g = pd.DataFrame({"Model": [GURUS[k].split(" - ")[0] for k in GURUS],
                                  "Score": [float(row[k]) for k in GURUS]})

                def guru_bars(g=g):
                    return alt.Chart(g).mark_bar(cornerRadiusEnd=4).encode(
                        x=alt.X("Score:Q", scale=alt.Scale(domain=[0, 100])),
                        y=alt.Y("Model:N", sort="-x", title=None),
                        color=alt.condition(alt.datum.Score >= 60, alt.value(BLUE),
                                            alt.value("#BFDBFE")),
                        tooltip=["Model:N", alt.Tooltip("Score:Q", format=".0f")],
                    ).properties(height=240)

                chart(guru_bars, lambda g=g: st.bar_chart(g.set_index("Model"), color=BLUE))

with tabs[1]:
    st.dataframe(sched, use_container_width=True, hide_index=True)
    st.dataframe(entry.drop(columns="weight"), use_container_width=True, hide_index=True)
    st.caption("Fair value = EPS × the lower of the 5-year average P/E and a growth-based P/E.")

with tabs[2]:
    r = st.columns(4)
    r[0].metric("Volatility (yearly)", f"{rm['Annual volatility']:.1%}")
    r[1].metric("Beta vs Nifty", f"{rm['Beta vs index']:.2f}")
    r[2].metric("Sharpe ratio", f"{rm['Sharpe ratio']:.2f}")
    r[3].metric("Max drawdown", f"{rm['Max drawdown']:.1%}")
    st.dataframe(mc.style.format(lambda v: inr(v)), use_container_width=True)
    st.markdown("**Year-by-year backtest return, %**")
    st.dataframe(yearly, use_container_width=True)

with tabs[3]:
    st.markdown(f"Weights for a **{prof.risk_profile}** investor: " + ", ".join(
        f"{k} {v}%" for k, v in PROFILE_WEIGHTS[prof.risk_profile].items() if v))
    st.dataframe(ranked[["name", "sector", "composite"] + list(GURUS)],
                 use_container_width=True, hide_index=True)
    st.markdown("**Rejected by filters and red-flag gates**")
    st.dataframe(rejected, use_container_width=True, hide_index=True)

with tabs[4]:
    q = st.text_input("Ask about your portfolio, e.g. 'What if IT stocks fall 15%?'")
    if q:
        summary = json.dumps({
            "profile": prof.risk_profile, "horizon_years": prof.horizon_years,
            "stocks": picks[["name", "sector", "weight", "composite", "pe", "roe_avg10"]]
            .round(3).to_dict("records"),
            "index_fund_core": core,
            "risk": {k: round(float(v), 3) for k, v in rm.items()},
        })
        st.markdown(answer_question(q, summary))

with st.expander("📘 Data dictionary (fundamentals CSV columns)"):
    st.table(pd.Series(FUNDAMENTAL_COLUMNS, name="Meaning"))
