import sqlite3
import pandas as pd
import yfinance as yf
from datetime import date

conn = sqlite3.connect("data/database.db")
recs_df = pd.read_sql("SELECT * FROM prices", conn)
conn.close()

print(f"Found {len(recs_df)} historical price records to evaluate...")

outcomes = []

for index, row in recs_df.iterrows():
    if pd.isna(row["price"]) or row["price"] == "":
        continue

    ticker = row["ticker"]
    original_price = float(row["price"])

    try:
        stock = yf.Ticker(ticker)
        history = stock.history(period="5d")

        if history.empty:
            print(f"  No data for {ticker}, skipping.")
            continue

        # Get prices at different points
        current_price = round(float(history["Close"].iloc[-1]), 2)

        # Calculate return percentages
        # Formula: ((current - original) / original) * 100
        return_pct = round(((current_price - original_price) / original_price) * 100, 2)

        # ── Outcome category ──────────────────────────────
        if return_pct >= 10:
            outcome = "Successful"
        elif return_pct >= -5:
            outcome = "Neutral"
        elif return_pct < -5:
            outcome = "Failed"
        else:
            outcome = "Too Volatile"

        # Build one row of results
        outcome_row = {
            "date":             row["date"],
            "ticker":           ticker,
            "original_price":   original_price,
            "current_price":    current_price,
            "return_pct":       return_pct,
            "outcome_category": outcome
        }

        outcomes.append(outcome_row)
        print(f"  {ticker}: {return_pct}% → {outcome}")

    except Exception as error:
        print(f"  ERROR with {ticker}: {error}")
        continue

# ── Save outcomes to database ─────────────────────────────────
if len(outcomes) == 0:
    print("No outcomes calculated.")
else:
    outcomes_df = pd.DataFrame(outcomes)

    conn = sqlite3.connect("data/database.db")
    for index, row in outcomes_df.iterrows():
        conn.execute("""
            INSERT OR IGNORE INTO outcomes (date, ticker, original_price, current_price, return_1day, outcome_category)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (row["date"], row["ticker"], row["original_price"], row["current_price"], row["return_pct"], row["outcome_category"]))
    conn.commit()
    conn.close()

    print(f"\nDone! Saved {len(outcomes_df)} outcomes.")
    print(outcomes_df[["ticker", "original_price", "current_price", "return_pct", "outcome_category"]].to_string())



