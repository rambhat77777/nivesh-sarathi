"""
Nivesh Sarathi AI - Streamlit app (educational prototype for the ICAI AICA Level 2 capstone).
Run locally:   streamlit run app.py
Deploy free:   push this folder to GitHub -> share.streamlit.io -> Create app
"""
import json
import os

import pandas as pd
import streamlit as st

from nivesh.data import load_sample, load_live, FUNDAMENTAL_COLUMNS
from nivesh.explain import explain_stock, answer_question
from nivesh.portfolio import build_portfolio, deployment_plan
from nivesh.profiler import (Investor, profile_investor, HORIZONS, FALL_REACTIONS,
                             EXPERIENCE, GOALS)
from nivesh.risk import risk_metrics, monte_carlo, backtest
from nivesh.scoring import run_screen, GURUS, PROFILE_WEIGHTS

st.set_page_config(page_title="Nivesh Sarathi AI", page_icon="📈", layout="wide")

# Let Streamlit Cloud secrets feed the LLM keys
for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "GEMINI_MODEL", "GROQ_MODEL"):
    try:
        if k in st.secrets and not os.getenv(k):
            os.environ[k] = st.secrets[k]
    except Exception:
        pass


def inr(x):
    return f"₹{x:,.0f}"


@st.cache_data
def get_data(source, uploaded_bytes=None):
    if source == "Live (yfinance + my fundamentals CSV)" and uploaded_bytes:
        import io
        return load_live(io.BytesIO(uploaded_bytes))
    return load_sample()


# ------------------------------------------------------------------ header
st.title("Nivesh Sarathi AI")
st.caption("Invest like the legends. Decide with clarity. Grow with confidence.")
st.warning("Educational prototype for the ICAI AICA Level 2 capstone. Not investment advice. "
           "Stock investments are subject to market risk; past performance does not "
           "indicate future results.", icon="⚠️")

# ------------------------------------------------------------------ sidebar: Golden Eight
with st.sidebar:
    st.header("Tell us about you")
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
        submitted = st.form_submit_button("Build my portfolio", type="primary")

    st.divider()
    st.subheader("Market settings")
    market_pe = st.number_input("Nifty 50 P/E today (enter current value)", 5.0, 60.0, 22.0)
    market_pe_avg = st.number_input("Nifty 50 long-term average P/E", 5.0, 60.0, 20.0)
    source = st.radio("Data source", ["Sample (synthetic, offline)",
                                      "Live (yfinance + my fundamentals CSV)"])
    upload = None
    if source.startswith("Live"):
        upload = st.file_uploader("Fundamentals CSV (columns as in README)", type="csv")
    use_llm = st.toggle("AI explanations (needs free Gemini/Groq key)",
                        value=bool(os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY")))

if not submitted and "ran" not in st.session_state:
    st.info("Answer the eight questions on the left and press **Build my portfolio**.")
    st.stop()
st.session_state["ran"] = True

investor = Investor(age, lump, monthly, horizon, goal, fall, efund, exp, res, excl)
prof = profile_investor(investor)
fund, prices, idx = get_data(source, upload.getvalue() if upload else None)
if source.startswith("Sample"):
    st.caption("Using SYNTHETIC sample companies (names end in '(synthetic)'). Switch to Live data "
               "for real NSE stocks.")

# ------------------------------------------------------------------ profile + gate
c1, c2, c3, c4 = st.columns(4)
c1.metric("Risk profile", prof.risk_profile)
c2.metric("Horizon", f"{prof.horizon_years} yrs")
c3.metric("Index-fund core", f"{prof.core_index_share:.0%}")
c4.metric("Stocks in portfolio", prof.n_stocks)
for w in prof.warnings:
    st.warning(w)
if not prof.suitable:
    st.error("Suitability gate: direct stocks are not suitable for you right now. "
             "Below is shown for learning only.")
    if not st.checkbox("Show the portfolio anyway (educational view)"):
        st.stop()

ranked, rejected = run_screen(fund, prices, idx, prof.risk_profile, excl)
picks, core = build_portfolio(ranked, prof, lump)
weights = dict(zip(picks["ticker"], picks["weight"]))
equity_amt = lump - core

tabs = st.tabs(["Portfolio", "Why this stock", "Deployment plan", "Returns & risk",
                "Backtest", "Screener", "Ask Sarathi"])

# ------------------------------------------------------------------ Portfolio
with tabs[0]:
    st.subheader(f"Your {prof.risk_profile.lower()} portfolio")
    a, b, c = st.columns(3)
    a.metric("Direct stocks", inr(equity_amt))
    b.metric("Nifty index fund core", inr(core))
    c.metric("Monthly SIP", inr(monthly))
    show = picks[["name", "sector", "cap_bucket", "composite", "models_passed", "weight",
                  "price", "shares", "invested"]].rename(columns={
        "name": "Company", "sector": "Sector", "cap_bucket": "Size", "composite": "Score",
        "models_passed": "Guru models passed", "weight": "Weight", "price": "Price ₹",
        "shares": "Shares", "invested": "Invested ₹"})
    st.dataframe(show.style.format({"Weight": "{:.1%}", "Price ₹": "{:,.1f}",
                                    "Invested ₹": "{:,.0f}", "Score": "{:.0f}"}),
                 use_container_width=True, hide_index=True)
    st.bar_chart(picks.groupby("sector")["weight"].sum().sort_values(ascending=False))
    st.caption(f"Stocks screened: {len(fund)} · passed all checks: {len(ranked)} · "
               f"rejected: {len(rejected)} (see Screener tab)")

# ------------------------------------------------------------------ Why this stock
with tabs[1]:
    st.subheader("Why each stock was chosen")
    for _, row in picks.iterrows():
        with st.expander(f"{row['name']} — score {row['composite']:.0f}/100"):
            st.markdown(explain_stock(row, prof.risk_profile, use_llm))
            st.bar_chart(pd.Series({k: row[k] for k in GURUS}, name="Score by guru model"))

# ------------------------------------------------------------------ Deployment plan
with tabs[2]:
    view, ratio, sched, entry = deployment_plan(picks, lump - core, monthly, market_pe,
                                                market_pe_avg)
    st.subheader("When and how to invest")
    st.info(f"Market P/E is {ratio:.2f}× its long-term average. {view}")
    st.dataframe(sched, use_container_width=True, hide_index=True)
    st.markdown("**Entry zones per stock**")
    st.dataframe(entry.drop(columns="weight"), use_container_width=True, hide_index=True)
    st.caption("Fair value = EPS × the lower of the 5-year average P/E and a growth-based P/E. "
               "A rough guide, not a price target.")

# ------------------------------------------------------------------ Returns & risk
with tabs[3]:
    st.subheader("What could you earn, and what could you lose?")
    rm = risk_metrics(prices, weights, idx, equity_amt)
    m = st.columns(3)
    m[0].metric("Volatility (yearly)", f"{rm['Annual volatility']:.1%}")
    m[1].metric("Worst historical fall", f"{rm['Max drawdown']:.1%}")
    m[2].metric("Beta vs Nifty", f"{rm['Beta vs index']:.2f}")
    st.error(f"In a bad year (1 in 20), the stock portion could fall by about "
             f"**{inr(rm['1-yr VaR 95% (Rs)'])}**.")
    mc, mu, sigma = monte_carlo(prices, weights, equity_amt, monthly, prof.horizon_years)
    st.markdown(f"**Range of outcomes over {prof.horizon_years} years** "
                f"(5,000 simulations; expected return capped at {min(mu, 0.15):.0%} a year)")
    st.line_chart(mc)
    st.dataframe(mc.style.format("{:,.0f}"), use_container_width=True)
    st.caption("These are simulated ranges from historical behaviour, not promises.")

# ------------------------------------------------------------------ Backtest
with tabs[4]:
    st.subheader("Has this selection worked before? (5 years)")
    curve, yearly, stats = backtest(prices, weights, idx)
    st.line_chart(curve)
    st.dataframe(stats.style.format("{:.1%}"), use_container_width=True)
    st.markdown("**Year-by-year return, %**")
    st.dataframe(yearly, use_container_width=True)
    st.caption("Limitation: today's picks applied to past prices (look-ahead bias). "
               "A walk-forward backtest with point-in-time data is the next build step.")

# ------------------------------------------------------------------ Screener
with tabs[5]:
    st.subheader("Full screen: every stock, every guru")
    st.markdown(f"Weights for a **{prof.risk_profile}** investor: " + ", ".join(
        f"{k} {v}%" for k, v in PROFILE_WEIGHTS[prof.risk_profile].items() if v))
    st.dataframe(ranked[["name", "sector", "composite"] + list(GURUS)],
                 use_container_width=True, hide_index=True)
    st.markdown("**Rejected by filters and red-flag gates**")
    st.dataframe(rejected, use_container_width=True, hide_index=True)

# ------------------------------------------------------------------ Ask Sarathi
with tabs[6]:
    st.subheader("Ask Sarathi")
    q = st.text_input("Ask about your portfolio, e.g. 'What if IT stocks fall 15%?'")
    if q:
        summary = json.dumps({
            "profile": prof.risk_profile, "horizon_years": prof.horizon_years,
            "stocks": picks[["name", "sector", "weight", "composite", "pe", "roe_avg10"]]
            .round(3).to_dict("records"),
            "risk": {k: round(float(v), 3) for k, v in rm.items()},
        })
        st.markdown(answer_question(q, summary))

with st.expander("Data dictionary (fundamentals CSV columns)"):
    st.table(pd.Series(FUNDAMENTAL_COLUMNS, name="Meaning"))
