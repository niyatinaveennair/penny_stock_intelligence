# Penny Stock Intelligence

A Streamlit dashboard that scans a watchlist of volatile small-cap and meme
stocks, scores each one on **opportunity** and **risk**, names the *behavioral*
pattern driving today's move, and then **grades its own past calls** against
what the price actually did.

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-charts-3F4F75?logo=plotly&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-6%20tables-003B57?logo=sqlite&logoColor=white)
![yfinance](https://img.shields.io/badge/yfinance-market%20data-7952B3)

> **Educational project. Not financial advice, and not a trading system.** The
> scoring weights are hand-tuned heuristics, not a fitted model. Read
> [Limitations](#limitations) before drawing any conclusion from a number in
> this dashboard.

Most screeners tell you *what* moved. This one tries to name *why the crowd*
moved it, warns you about the cognitive bias that pattern tends to trigger, and
keeps a scoreboard of how its own recommendations aged.

---

## Contents

- [Pipeline](#pipeline)
- [The scoring model](#the-scoring-model)
- [Behavioral signals](#behavioral-signals)
- [Grading its own calls](#grading-its-own-calls)
- [The dashboard](#the-dashboard)
- [Running it](#running-it)
- [Project structure](#project-structure)
- [Data model](#data-model)
- [Limitations](#limitations)

---

## Pipeline

Four scripts, run in order. Each writes to a shared SQLite database, so history
accumulates across days and the system can look back at itself.

```mermaid
flowchart TD
    T["data/tickers.csv<br/>watchlist: ticker, company, sector"] --> F

    subgraph ingest ["fetch_data.py - ingest and score"]
        F["yfinance<br/>5d + 1y history"] --> FEAT["Feature derivation<br/>rel. volume, momentum,<br/>liquidity, volatility"]
        N["NewsAPI<br/>latest headline"] --> SENT["Keyword sentiment<br/>base 50, +/-10 per match"]
        SENT --> FEAT
        FEAT --> SC["Composite scores<br/>opportunity + risk"]
        SC --> BEH["Behavioral signal<br/>+ bias warning"]
    end

    DB0["database.py<br/>creates 6-table schema"] -.->|run once| DB
    BEH --> DB[("data/database.db<br/>SQLite")]
    BEH --> CSV["data/daily_scan.csv<br/>committed sample snapshot"]

    DB --> APP["app.py<br/>Streamlit dashboard"]
    CSV --> APP
    DB --> OUT["outcomes.py<br/>re-price past snapshots"]
    OUT -->|"Successful / Neutral / Failed"| DB
    DB --> PERF["Recommendation<br/>performance panel"]
    PERF --> APP
```

`fetch_data.py` is the core. For each ticker it pulls 5-day and 1-year history
from Yahoo Finance via `yfinance`, derives volume and volatility features,
fetches the latest headline from NewsAPI, and turns all of it into two composite
scores.

## The scoring model

Every input is clamped to 0–100 first, then combined with fixed weights.

**Opportunity score** — how much attention this stock is getting right now:

| Component | Weight | Derived from |
|---|---:|---|
| Relative volume | 30% | today's volume ÷ 5-day average |
| Momentum | 25% | daily % change, centered at 50 |
| Liquidity | 20% | raw share volume |
| Price movement | 15% | absolute daily % change |
| News catalyst | 10% | headline sentiment |

**Risk score** — how likely you are to get hurt:

| Component | Weight | Derived from |
|---|---:|---|
| Volatility | 35% | stdev of 5-day close-to-close returns |
| Liquidity risk | 30% | inverse of share volume |
| Spike risk | 25% | absolute daily % change |
| Missing data | 10% | flat penalty when no news was found |

### Why two scores instead of one

The two are deliberately **not** collapsed into a single ranking. A stock can be
high-opportunity and high-risk simultaneously, and flattening that into one
number is exactly what gets beginners hurt — it lets a violent, illiquid spike
outrank a steady mover because the composite can't express *"attractive but
dangerous."*

Note that daily price movement feeds **both** scores, in opposite directions: as
`price_movement_score` (opportunity) and `spike_risk` (risk). That's
intentional. A 12% move is genuinely interesting and genuinely dangerous, and a
single score would have to pick one story.

The recommendation layer reads both axes:

| Recommendation | Condition |
|---|---|
| **Strong Watchlist Candidate** | opportunity ≥ 75 **and** risk ≤ 60 |
| **High Risk Momentum Candidate** | opportunity ≥ 75 **and** risk > 60 |
| **Watchlist Only** | opportunity 50–74 |
| **Avoid / Too Risky** | risk ≥ 80 |
| **Needs More Data** | everything else |

Every recommendation ships with a generated plain-English reason, so no number
appears in the UI without an explanation next to it.

Sentiment is a **transparent keyword count**, not an ML model: a headline starts
at 50 and moves ±10 per matched positive/negative word. It's crude on purpose,
and the README says so rather than dressing it up as NLP.

## Behavioral signals

The part I'd point at first. Price change, relative volume, and sentiment
combine into a named crowd-psychology pattern, each carrying a plain explanation
and a matching bias warning:

| Signal | Fires when | Bias it warns about |
|---|---|---|
| **FOMO Momentum** | up ≥ 5%, volume ≥ 2×, positive news | Chasing after a spike |
| **Hype Spike** | up ≥ 10%, volume ≥ 3×, sentiment *not* backing it | Mistaking attention for substance |
| **Fear Driven Selloff** | down ≥ 5% on ≥ 2× volume | Panic selling into an overreaction |
| **Panic Reversal** | down ≥ 5% on *below*-average volume | Acting on one day of thin data |
| **Crowd Overreaction** | absolute move ≥ 15% | Following the crowd at the extreme |
| **Low Attention Opportunity** | moving ≥ 3% but volume < 1× | Liquidity risk on entry and exit |

The distinction between **Fear Driven Selloff** and **Panic Reversal** is the
most useful one here: same price direction, opposite volume. Volume is what
tells you whether the move still has fuel behind it, and collapsing both into
"stock down 6%" throws that away.

Pairing each signal with the bias it triggers is the actual design intent. The
tool is aimed at a beginner, and a beginner's real failure mode isn't bad data —
it's a predictable emotional reaction to ordinary data.

## Grading its own calls

`outcomes.py` walks every historical price snapshot in the database, re-prices
each ticker today, and buckets the result:

| Outcome | Return |
|---|---|
| **Successful** | ≥ +10% |
| **Neutral** | −5% to +10% |
| **Failed** | < −5% |

The dashboard surfaces this as a recommendation-performance panel with average
return by outcome category.

This is the honest part of the project, and the reason it exists. A screener
that never checks itself can claim anything — building the feedback loop is what
separates a scoring toy from something that can be evaluated and improved.

## The dashboard

`app.py` is ~400 lines of Streamlit:

| Section | What it does |
|---|---|
| **Sidebar filters** | Sector, minimum relative volume, max price, risk-level toggles |
| **Ranked table** | Filtered results with scores, recommendations, and reasons |
| **Charts** (Plotly) | Top 10 by relative volume, top 10 by daily change, sector breakdown |
| **Stock detail view** | Per-ticker score breakdown and behavioral analysis |
| **Recommendation performance** | How past calls resolved, average return by outcome |
| **Paper trading simulator** | Buy/sell against a $10,000 starting balance |

The **paper trading simulator** persists every trade to the `paper_trades` table
with a running `balance_after`, rejects buys that exceed the current balance,
and renders trade history plus a portfolio summary. It closes the loop: read a
signal, act on it, and see later whether it worked — without risking money.

## Running it

A real scan snapshot is committed at `data/daily_scan.csv`, so you can see the
dashboard immediately with no API key and no fetch:

```bash
pip install -r requirements.txt
streamlit run app.py
```

To run the full pipeline against live data:

```bash
cp .env.example .env      # then paste in a free key from newsapi.org/register
python database.py        # once, creates data/database.db
python fetch_data.py      # ~20-30s for 15 tickers
streamlit run app.py
```

Then, once a few days of snapshots have accumulated:

```bash
python outcomes.py
```

The NewsAPI key is **optional** — without it the news catalyst reads "No news
found" and the catalyst component scores 0, but the price and volume pipeline
runs normally. The key is read from the environment via `python-dotenv`; nothing
sensitive is committed.

The watchlist lives in `data/tickers.csv` (ticker, company name, sector, notes).
It ships with 15 names, mostly meme and low-float tickers like GME, AMC, SNDL,
and BB, because those are where these behavioral patterns are actually visible.
Add rows to scan more.

## Project structure

```
├── database.py           # schema definition, 6 tables, run once
├── fetch_data.py         # ingest + feature derivation + all scoring
├── outcomes.py           # re-prices past calls, grades them
├── app.py                # Streamlit dashboard (~400 lines)
├── requirements.txt
├── .env.example          # NEWSAPI_KEY placeholder
├── .streamlit/
│   └── config.toml       # theme
└── data/
    ├── tickers.csv       # the watchlist you edit
    ├── daily_scan.csv    # committed sample snapshot, makes the app runnable on clone
    ├── sample_stocks.csv # static fixture
    └── database.db       # generated, gitignored
```

## Data model

Six SQLite tables in `data/database.db`:

| Table | Holds |
|---|---|
| `stocks` | ticker → company name, sector |
| `prices` | daily price, change %, volume, relative volume |
| `score_history` | every score component, per ticker per day |
| `recommendations` | the call made each day and its stated reason |
| `outcomes` | how each past call actually resolved |
| `paper_trades` | simulator buy/sell ledger with running balance |

Scores are stored **decomposed** rather than as a single total, so a past
recommendation can be re-explained component by component instead of being an
unauditable number. That's what makes `outcomes.py` able to ask *which
component* was misleading, not just *was the call wrong.*

Writes use `INSERT OR IGNORE`, so re-running `fetch_data.py` on the same day is
idempotent rather than duplicating rows.

## Limitations

Stated plainly, since these are the first things a reviewer would ask:

- **The weights are hand-picked, not fitted.** They encode a reasonable prior
  about what matters. They are not backtested, cross-validated, or optimized
  against realized returns.
- **Sentiment is keyword matching on a single headline.** No handling of
  negation, sarcasm, or context, and one headline is a thin signal for a whole
  trading day.
- **`prices` and `score_history` store numbers as `TEXT`.** A real schema bug —
  it forces casts on read and blocks numeric comparison or ordering in SQL.
  Worth migrating to `REAL`; `paper_trades` already does this correctly.
- **Outcome grading uses whatever "today" is when you run it,** so the holding
  period isn't fixed across rows. The `outcomes` table has
  `return_1day`/`3day`/`5day` columns for a proper fixed-horizon version, and
  only the first is currently populated.
- **No survivorship or delisting handling.** Tickers that stop trading drop
  silently out of the scan, which biases the outcome statistics upward.
- **Sequential API calls.** 15 tickers take 20–30 seconds because requests are
  serial. Fine at this size; the obvious fix is batching or async.
- **NewsAPI free tier** rate-limits and restricts historical range, so the
  catalyst component is the least reliable input in the model.

## Tech stack

**Streamlit** · **pandas** · **Plotly** · **SQLite** · **yfinance** ·
**NewsAPI** · **python-dotenv**
