# ============================================================
# app.py — Penny Stock Intelligence Dashboard (Stage 1)
# ============================================================
# This file builds a dashboard using Streamlit.
# Streamlit turns normal Python code into a web app.
# Every time you run this file, it opens in your browser.
# ============================================================

# IMPORTS — these are the tools we're borrowing
import streamlit as st   # builds the web dashboard
import pandas as pd      # reads and filters our CSV data
import plotly.express as px  # makes charts
import sqlite3
import yfinance as yf #import data from yahoo finance
from datetime import date
today = date.today().isoformat()

# ============================================================
# STEP 1: PAGE SETUP
# This runs first and sets the browser tab title and layout.
# "wide" means the page uses the full width of your screen.
# ============================================================
st.set_page_config(page_title="Penny Stock Intelligence", layout="wide")

# This shows the big title at the top of the page
st.title("🪙 Penny Stock Intelligence Dashboard")

# This shows a small note under the title
st.caption("NOT to be used for real financial advice.")

# ============================================================
# STEP 2: LOAD THE DATA
# We read the CSV file into a "DataFrame" (think: Excel table).
# The variable df holds all the rows and columns.
# ============================================================
df = pd.read_csv("data/daily_scan.csv")

# ============================================================
# STEP 3: SIDEBAR FILTERS
# st.sidebar puts controls on the left panel.
# The user picks options, and we store them in variables.
# ============================================================
st.sidebar.header("Filters")

# --- Filter 1: Sector dropdown ---
# We get all unique sector names from the data, then add "All" at the front.
all_sectors = ["All"] + df["sector"].unique().tolist()
chosen_sector = st.sidebar.selectbox("Choose a Sector", all_sectors)

# --- Filter 2: Minimum relative volume ---
# A slider from 0 to 35. Default starts at 1.0.
min_rel_vol = st.sidebar.slider("Minimum Relative Volume", 0.0, 35.0, 1.0)

# --- Filter 3: Maximum price ---
# A slider from 0 to 300. Default starts at 300 (shows everything).
max_price = st.sidebar.slider("Maximum Stock Price ($)", 0.0, 300.0, 300.0)

# --- Filter 4: Risk level checkboxes ---
# Each checkbox is True (checked) or False (unchecked).
show_low_risk    = st.sidebar.checkbox("Show Low Risk (Volatility under 40)",    value=True)
show_medium_risk = st.sidebar.checkbox("Show Medium Risk (Volatility 40 to 70)", value=True)
show_high_risk   = st.sidebar.checkbox("Show High Risk (Volatility over 70)",    value=True)

# ============================================================
# STEP 4: APPLY THE FILTERS
# We start with all the data, then remove rows that don't match.
# Each line below narrows the data further.
# ============================================================

# Start with a copy of the full table
filtered = df.copy()

# Apply sector filter (skip if user picked "All")
if chosen_sector != "All":
    filtered = filtered[filtered["sector"] == chosen_sector]

# Keep only rows where relative_volume is >= the slider value
filtered = filtered[filtered["relative_volume"] >= min_rel_vol]

# Keep only rows where price is <= the slider value
filtered = filtered[filtered["price"] <= max_price]

# Apply risk checkboxes
# We build a list of True/False for each row, then keep only the ones we want
if not show_low_risk:
    filtered = filtered[filtered["volatility_score"] >= 40]

if not show_medium_risk:
    filtered = filtered[
        (filtered["volatility_score"] < 40) | (filtered["volatility_score"] > 70)
    ]

if not show_high_risk:
    filtered = filtered[filtered["volatility_score"] <= 70]

# ============================================================
# STEP 5: SORT THE TABLE
# The user picks which column to sort by.
# We sort the filtered data from highest to lowest.
# ============================================================
sort_options = {
    "Daily Change %":    "daily_change_pct",
    "Relative Volume":   "relative_volume",
    "Sentiment Score":   "sentiment_score",
    "Volatility Score":  "volatility_score"
}

chosen_sort_label = st.selectbox("Sort table by:", list(sort_options.keys()))
chosen_sort_column = sort_options[chosen_sort_label]

# Sort the data (ascending=False means highest first)
filtered = filtered.sort_values(chosen_sort_column, ascending=False)

# ============================================================
# STEP 6: SHOW THE TABLE
# We pick which columns to display and rename them nicely.
# ============================================================
st.subheader(f"Stocks — {len(filtered)} results")

# Pick only the columns we want to show
display_columns = [
    "rank", "ticker", "company_name", "sector", "price",
    "daily_change_pct", "relative_volume",
    "opportunity_score", "risk_score", "risk_category",
    "risk_warning", "score_explanation", "recommendation",
    "behavioral_signal", "behavioral_explanation", "bias_warning",
    "ai_explanation",
    "recommendation_reason"
]

column_labels = {
    "rank":             "Rank",
    "ticker":           "Ticker",
    "company_name":     "Company",
    "sector":           "Sector",
    "price":            "Price ($)",
    "daily_change_pct": "Daily Change %",
    "relative_volume":  "Rel. Volume",
    "opportunity_score":"Opportunity Score",
    "risk_score":       "Risk Score",
    "risk_category":    "Risk Category",
    "risk_warning":     "Warnings",
    "score_explanation":"Why",
    "recommendation":        "Recommendation",
    "recommendation_reason": "Reason",
    "behavioral_signal":      "Behavioral Signal",
    "ai_explanation": "AI Explanation",
    "behavioral_explanation": "Behavioral Explanation",
    "bias_warning":           "Bias Warning"
}

st.dataframe(
    filtered[display_columns].rename(columns=column_labels),
    use_container_width=True,
    hide_index=True
)

# ============================================================
# STEP 7: CHARTS
# We make 3 charts below the table.
# col1 and col2 put two charts side by side.
# ============================================================
st.divider()  # draws a horizontal line

col1, col2 = st.columns(2)  # split screen into 2 columns

# --- Chart 1: Top 10 by Relative Volume ---
with col1:
    st.subheader("Top 10 by Relative Volume")

    # Get the 10 rows with the highest relative_volume
    top_by_volume = filtered.nlargest(10, "relative_volume")

    # Make a bar chart
    chart1 = px.bar(
        top_by_volume,
        x="ticker",
        y="relative_volume",
        color="relative_volume",
        color_continuous_scale="Oranges"
    )
    st.plotly_chart(chart1, use_container_width=True)

# --- Chart 2: Top 10 by Daily Change ---
with col2:
    st.subheader("Top 10 by Daily Change %")

    top_by_change = filtered.nlargest(10, "daily_change_pct")

    chart2 = px.bar(
        top_by_change,
        x="ticker",
        y="daily_change_pct",
        color="daily_change_pct",
        color_continuous_scale="RdYlGn"  # red = bad, yellow = neutral, green = good
    )
    st.plotly_chart(chart2, use_container_width=True)

# --- Chart 3: Sector breakdown (pie chart) ---
st.subheader("Sector Breakdown")

# Count how many stocks are in each sector
sector_counts = filtered["sector"].value_counts().reset_index()
sector_counts.columns = ["Sector", "Count"]

chart3 = px.pie(
    sector_counts,
    names="Sector",
    values="Count",
    hole=0.4, # makes it a donut shape
    color_discrete_sequence=["#FFD700", "#1a3a6b", "#2ecc71", "#f39c12", "#3498db"]
)
st.plotly_chart(chart3, use_container_width=True)

# ============================================================
# STEP 8: FOOTER NOTE
# Always remind the user this is not financial advice.
# ============================================================
st.divider()
st.caption("This dashboard is NOT REAL financial advice")



#### STAGE 6 STUFF
st.subheader("Stock Detail View")
selected_ticker = st.selectbox("Select a stock to view details", filtered["ticker"])

stock_detail = df[df["ticker"] == selected_ticker]
row = stock_detail.iloc[0]

st.write("Company:", row["company_name"])
st.write("Sector:", row["sector"])
st.write("Price:", row["price"])
st.write("AI Explanation:", row["ai_explanation"])


# Fetch price history for the selected stock
stock = yf.Ticker(selected_ticker)
price_history = stock.history(period="1mo")

# Price chart
chart_price = px.line(
    price_history,
    y="Close",
    title="Price History"
)
st.plotly_chart(chart_price, use_container_width=True)

# Volume chart
chart_volume = px.line(
    price_history,
    y="Volume",
    title="Volume History"
)
st.plotly_chart(chart_volume, use_container_width=True)

# score breakdown and explanation section
st.subheader("Score Breakdown")
st.write("Opportunity score:", row["opportunity_score"])
st.write("Risk score:", row["risk_score"])
st.write("Risk category:", row["risk_category"])
st.write("Risk warnings:", row["risk_warning"])
st.write("score_explanation:", row["score_explanation"])
st.write("Recommendation:", row["recommendation"])
st.write("Reason:", row["recommendation_reason"])
st.write("Latest News:", row["news_catalyst"])

st.divider()
st.subheader("🧠 Behavioral Analysis")
st.write("Behavioral Signal:", row["behavioral_signal"])
st.write("What this means:", row["behavioral_explanation"])
st.write("Bias Warning:", row["bias_warning"])

st.divider()
st.subheader("Historical Recommendations")
conn = sqlite3.connect("data/database.db")
history_df = pd.read_sql("SELECT * FROM recommendations ORDER BY date DESC", conn)
st.dataframe(history_df)
conn.close()

st.divider()
st.subheader("📊 Recommendation Performance")

conn = sqlite3.connect("data/database.db")
outcomes_df = pd.read_sql("SELECT * FROM outcomes", conn)
conn.close()

if outcomes_df.empty:
    st.write("No outcome data yet. Run outcomes.py first.")
else:
    # Show overall outcomes table
    st.dataframe(outcomes_df, use_container_width=True)

    # Show average return by outcome category
    st.subheader("Average Return by Outcome")
    outcomes_df["return_pct"] = outcomes_df["return_1day"].astype(float)
    avg_returns = outcomes_df.groupby("outcome_category")["return_pct"].mean().reset_index()
    avg_returns.columns = ["Outcome", "Average Return %"]

    chart = px.bar(
        avg_returns,
        x="Outcome",
        y="Average Return %",
        color="Outcome",
        title="Average Return by Outcome Category"
    )
    st.plotly_chart(chart, use_container_width=True)

# ============================================================
# STAGE 13: PAPER TRADING
# ============================================================
st.divider()
st.subheader("💰 Paper Trading Simulator")
st.caption("Simulate trades with fake money. Not real financial advice.")

# ── Load trade history from database ─────────────────────────
conn = sqlite3.connect("data/database.db")
trades_df = pd.read_sql("SELECT * FROM paper_trades ORDER BY date DESC", conn)
conn.close()

# ── Calculate current balance ─────────────────────────────────
# Start with $10,000. Subtract buys, add sells.
starting_balance = 10000.00

if trades_df.empty:
    current_balance = starting_balance
else:
    current_balance = trades_df.iloc[0]["balance_after"]

st.metric("Current Balance", f"${current_balance:,.2f}",
          delta=f"${current_balance - starting_balance:,.2f} from start")

# ── Trade controls ────────────────────────────────────────────
st.subheader("Make a Trade")

col1, col2, col3 = st.columns(3)

with col1:
    trade_ticker = st.selectbox("Select Stock", filtered["ticker"], key="trade_ticker")

with col2:
    trade_action = st.selectbox("Action", ["Buy", "Sell"], key="trade_action")

with col3:
    trade_shares = st.number_input("Number of Shares", min_value=1, value=10, step=1)

# Get current price for selected stock
trade_price_row = df[df["ticker"] == trade_ticker]
if not trade_price_row.empty:
    trade_price = float(trade_price_row.iloc[0]["price"])
    trade_total = round(trade_price * trade_shares, 2)
    st.write(f"Current Price: ${trade_price} | Total Value: ${trade_total:,.2f}")

# ── Execute trade button ──────────────────────────────────────
if st.button(f"Execute {trade_action}"):
    if trade_action == "Buy" and trade_total > current_balance:
        st.error("Not enough balance to make this trade!")
    else:
        # Calculate new balance
        if trade_action == "Buy":
            new_balance = round(current_balance - trade_total, 2)
        else:
            new_balance = round(current_balance + trade_total, 2)

        # Save trade to database
        conn = sqlite3.connect("data/database.db")
        conn.execute("""
            INSERT INTO paper_trades (date, ticker, action, price, shares, total_value, balance_after)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (today, trade_ticker, trade_action, trade_price, trade_shares, trade_total, new_balance))
        conn.commit()
        conn.close()

        st.success(f"{trade_action} executed! {trade_shares} shares of {trade_ticker} at ${trade_price}. New balance: ${new_balance:,.2f}")
        st.rerun()

# ── Show trade history ────────────────────────────────────────
if not trades_df.empty:
    st.subheader("Trade History")
    st.dataframe(trades_df, use_container_width=True, hide_index=True)

    # ── Portfolio summary ─────────────────────────────────────
    st.subheader("Portfolio Summary")

    # Calculate total spent on buys and total received from sells
    buys = trades_df[trades_df["action"] == "Buy"]["total_value"].sum()
    sells = trades_df[trades_df["action"] == "Sell"]["total_value"].sum()
    total_trades = len(trades_df)
    total_profit = round(sells - buys, 2)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Trades", total_trades)
    col2.metric("Total Spent", f"${buys:,.2f}")
    col3.metric("Total Received", f"${sells:,.2f}")
    col4.metric("Net P&L", f"${total_profit:,.2f}",
                delta="profit" if total_profit >= 0 else "loss")
else:
    st.info("No trades yet. Make your first trade above!")