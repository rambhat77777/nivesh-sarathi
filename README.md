# Nivesh Sarathi AI — starter build (v0.1)

Explainable, multi-guru stock portfolio engine for Indian retail investors.
Educational prototype for the ICAI AICA Level 2 capstone. **Not investment advice.**

## What's in the box

| File | Build step | What it does |
|---|---|---|
| `nivesh/profiler.py` | 1 | Golden Eight inputs → risk profile, suitability gate, index-fund core share, number of stocks |
| `nivesh/data.py` | 2 | Loads sample data (offline) or live data (yfinance prices + your fundamentals CSV) |
| `nivesh/scoring.py` | 3–4 | Universe filter, red-flag gates (Altman, Beneish, pledge, auditor, cash conversion), 9 guru models, profile-weighted composite score |
| `nivesh/portfolio.py` | 5–6 | Weights with 10% stock / 25% sector caps, rupee amounts and shares, tranche plan, entry zones |
| `nivesh/risk.py` | 7 | Volatility, beta, max drawdown, VaR in rupees, Monte Carlo return ranges, 5-year backtest |
| `nivesh/explain.py` | 8 | "Why this stock" text and Ask Sarathi chatbot via free Gemini or Groq API, with a rule-based fallback |
| `app.py` | 9 | Streamlit web app tying it all together |
| `make_sample_data.py` | – | Creates 40 **synthetic** companies + 10 years of prices so everything runs offline |
| `test_engine.py` | – | End-to-end check without the web app |

## Run it in Google Colab (no installation on your laptop)

```python
!pip install streamlit yfinance -q
# upload the project zip to Colab, then:
!unzip -o nivesh_sarathi.zip && cd nivesh_sarathi
!python make_sample_data.py && python test_engine.py
```
To see the web app from Colab, the simplest route is deploying to Streamlit Community Cloud (below).

## Run it on your laptop

```bash
pip install -r requirements.txt
python make_sample_data.py
streamlit run app.py
```

## Deploy free on Streamlit Community Cloud

1. Create a free GitHub account and a new repository; upload all files in this folder (including `data/`).
2. Go to share.streamlit.io, sign in with GitHub, click **Create app**, pick the repo and `app.py`.
3. Optional AI explanations: in the app's **Settings → Secrets** add
   ```
   GEMINI_API_KEY = "your-free-key-from-Google-AI-Studio"
   ```
   or `GROQ_API_KEY = "..."` from console.groq.com. Model names change; override with
   `GEMINI_MODEL` / `GROQ_MODEL` if the default stops working.

## Switching to real NSE data

1. Fill a CSV with one row per company using the columns listed in `nivesh/data.py`
   (`FUNDAMENTAL_COLUMNS`) — Screener.in exports cover most of them; Altman Z, Beneish M
   and Piotroski can be calculated in Excel from the annual statements.
2. In the app, choose **Live** and upload the CSV. Prices download from Yahoo Finance
   (`TICKER.NS`, Nifty 50 = `^NSEI`).

## Known limitations (say these in the presentation)

- Sample data is synthetic: company names end in "(synthetic)".
- Backtest applies today's picks to past prices (look-ahead bias). Next step: walk-forward test
  with point-in-time fundamentals.
- ML confirmation layer not yet built (Step 7b in the prompt pack).
- Guru thresholds are starting points; calibrate and cite them in the report.
