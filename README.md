# Penny Stock Intelligence

A Streamlit dashboard that scans a watchlist of volatile small-cap and meme
stocks, scores each one on **opportunity** and **risk**, labels the *behavioral*
pattern driving today's move, and then grades its own past calls against what
the price actually did.

> Educational project. Not financial advice, and not a trading system. The
> scoring weights are hand-tuned heuristics, not a fitted model — see
> [Limitations](#limitations).

The thing that makes this more than a stock screener is the last two pieces.
Most screeners tell you *what* moved. This one tries to name *why* the crowd
moved it, warns you about the cognitive bias that pattern tends to trigger, and
keeps a scoreboard of how its own recommendations aged.

## Pipeline

Four scripts, run in order. Each one writes to a shared SQLite database so
history accumulates across days.

```
database.py    creates the schema (6 tables), run once
     ↓
fetch_data.py  pulls prices + news, computes all scores, writes a daily snapshot
     ↓
app.py         the Streamlit dashboard
     ↓
outcomes.py    re-prices past snapshots and grades them Successful/Neutral/Failed
```

`fetch_data.py` is the core. For each ticker it pulls 5-day and 1-year history
from Yahoo Finance via `yfinance`, derives volume and volatility features,
fetches the latest headline from NewsAPI, and turns all of it into two composite
scores.

## The scoring model

Every input is clamped to 0–100 first, then combined with fixed weights.

**Opportunity score** — how much attention this stock is getting right now:

| Component | Weight | Derived from |
|---|---|---|
| Relative volume | 30% | today's volume ÷ 5-day average |
| Momentum | 25% | daily % change, centered at 50 |
| Liquidity | 20% | raw share volume |
| Price movement | 15% | absolute daily % change |
| News catalyst | 10% | headline sentiment |

**Risk score** — how likely you are to get hurt:

| Component | Weight | Derived from |
|---|---|---|
| Volatility | 35% | stdev of 5-day close-to-close returns |
| Liquidity risk | 30% | inverse of share volume |
| Spike risk | 25% | absolute daily % change |
| Missing data | 10% | flat penalty when no news was found |

The two scores are deliberately *not* collapsed into one number. A stock can be
high-opportunity and high-risk at the same time, and flattening that into a
single ranking is exactly the thing that gets beginners hurt. The recommendation
layer reads both:

- **Strong Watchlist Candidate** — opportunity ≥ 75, risk ≤ 60
- **High Risk Momentum Candidate** — opportunity ≥ 75, risk > 60
- **Watchlist Only** — opportunity 50–74
- **Avoid / Too Risky** — risk ≥ 80
- **Needs More Data** — everything else

Sentiment is a transparent keyword count, not an ML model: a headline starts at
50 and moves ±10 per matched positive/negative word. It's crude on purpose, and
the README says so rather than dressing it up.

## Behavioral signals

The part I'd point at first. Price change, relative volume, and sentiment get
combined into a named crowd-psychology pattern, each of which carries a plain
explanation and a matching bias warning:

| Signal | Fires when |
|---|---|
| **FOMO Momentum** | up ≥ 5%, volume ≥ 2×, positive news |
| **Hype Spike** | up ≥ 10%, volume ≥ 3×, but sentiment isn't backing it |
| **Fear Driven Selloff** | down ≥ 5% on ≥ 2× volume |
| **Panic Reversal** | down ≥ 5% on *below*-average volume — selloff losing steam |
| **Crowd Overreaction** | absolute move ≥ 15% |
| **Low Attention Opportunity** | moving ≥ 3% but nobody's watching yet |

The distinction between *Fear Driven Selloff* and *Panic Reversal* is the one I
find most useful — same direction, opposite volume, and the volume is what tells
you whether the move still has fuel behind it.

## Grading its own calls

`outcomes.py` walks every historical price snapshot in the database, re-prices
each ticker today, and buckets the result: **Successful** (≥ +10%), **Neutral**
(−5% to +10%), or **Failed** (< −5%). The dashboard surfaces this as a
recommendation-performance panel with average return by outcome category.

This is the honest part of the project. A screener that never checks itself can
claim anything.

## The dashboard

`app.py` is ~400 lines of Streamlit:

- **Sidebar filters** — sector, minimum relative volume, max price, risk-level toggles
- **Ranked table** of filtered results with scores and recommendations
- **Charts** (Plotly) — top 10 by relative volume, top 10 by daily change, sector breakdown
- **Stock detail view** — per-ticker score breakdown and behavioral analysis
- **Recommendation performance** — how past calls actually did
- **Paper trading simulator** — buy/sell against a starting balance, with trade
  history and a portfolio summary persisted to the `paper_trades` table

## Running it

A real scan snapshot is committed at `data/daily_scan.csv`, so you can see the
dashboard immediately without an API key or a fetch:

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

Then, after a few days of snapshots have built up:

```bash
python outcomes.py
```

The NewsAPI key is optional — without it the news catalyst reads "No news found"
and the catalyst component scores 0, but the price and volume pipeline runs
normally.

The watchlist lives in `data/tickers.csv` (ticker, company name, sector, notes).
Add rows to scan more stocks. It ships with 15, mostly meme and low-float names
like GME, AMC, SNDL, and BB, because those are where these behavioral patterns
are actually visible.

## Data model

Six SQLite tables in `data/database.db`:

| Table | Holds |
|---|---|
| `stocks` | ticker → company name, sector |
| `prices` | daily price, change %, volume, relative volume |
| `score_history` | every score component, per ticker per day |
| `recommendations` | the call made each day and its stated reason |
| `outcomes` | how each past call actually resolved |
| `paper_trades` | simulator buy/sell ledger |

Writes use `INSERT OR IGNORE`, so re-running `fetch_data.py` on the same day is
idempotent rather than duplicating rows.

## Limitations

Worth stating plainly, since these are the first things a reviewer would ask:

- **The weights are hand-picked, not fitted.** They encode a reasonable prior
  about what matters; they are not backtested or optimized against returns.
- **Sentiment is keyword matching on a single headline.** It has no notion of
  negation, sarcasm, or context, and one headline is a thin signal.
- **`prices` and `score_history` store numbers as `TEXT`.** A schema fix worth
  making — it forces casts on read and prevents numeric comparison in SQL.
- **Outcome grading uses whatever "today" is when you run it**, so the holding
  period isn't fixed across rows. The table has `return_1day`/`3day`/`5day`
  columns for a proper fixed-horizon version, currently only the first is filled.
- **No survivorship or delisting handling.** Tickers that stop trading just drop
  out of the scan.
