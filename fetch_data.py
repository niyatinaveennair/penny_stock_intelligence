import yfinance as yf
import pandas as pd
from datetime import date
import sqlite3
import requests
import os
from dotenv import load_dotenv

# Reads NEWSAPI_KEY out of a local .env file. See .env.example.
load_dotenv()

# ============================================================
# ALL FUNCTIONS DEFINED FIRST
# ============================================================

def get_news(ticker):
    try:
        api_key = os.environ.get("NEWSAPI_KEY")
        if not api_key:
            return "No news found", 0
        url = f"https://newsapi.org/v2/everything?q={ticker}&sortBy=publishedAt&pageSize=1&apiKey={api_key}"
        response = requests.get(url, timeout=5)
        data = response.json()
        if data["totalResults"] == 0:
            return "No news found", 0
        headline = data["articles"][0]["title"]
        positive_words = ["up", "beats", "gains", "rises", "high", "growth", "profit", "surges", "jumps", "strong", "win", "deal"]
        negative_words = ["down", "falls", "loss", "drops", "low", "crash", "miss", "weak", "decline", "cut", "fail", "risk"]
        score = 50
        headline_lower = headline.lower()
        for word in positive_words:
            if word in headline_lower:
                score += 10
        for word in negative_words:
            if word in headline_lower:
                score -= 10
        score = max(0, min(100, score))
        return headline, score
    except Exception as error:
        return "No news found", 0


def clamp(value):
    return max(0, min(100, value))


def explain_score(row):
    reasons = []
    if row["relative_volume_score"] >= 70:
        reasons.append("very high trading activity")
    elif row["relative_volume_score"] >= 40:
        reasons.append("moderate trading activity")
    else:
        reasons.append("low trading activity")
    if row["momentum_score"] >= 70:
        reasons.append("strong upward momentum")
    elif row["momentum_score"] <= 30:
        reasons.append("falling price momentum")
    else:
        reasons.append("neutral momentum")
    if row["liquidity_score"] >= 60:
        reasons.append("good liquidity")
    else:
        reasons.append("low liquidity")
    return "This stock has " + ", ".join(reasons) + "."


def get_risk_category(score):
    if score >= 75:
        return "Extreme Risk"
    elif score >= 60:
        return "High Risk"
    elif score >= 40:
        return "Medium Risk"
    else:
        return "Low Risk"


def get_risk_warning(row):
    warnings = []
    if row["volatility_risk"] >= 70:
        warnings.append("Price is highly volatile")
    if row["liquidity_risk"] >= 70:
        warnings.append("Volume is too low to trade safely")
    if row["spike_risk"] >= 70:
        warnings.append("Price moved too sharply today")
    if row["missing_data_risk"] == 50:
        warnings.append("No news catalyst found")
    if row["risk_category"] == "Extreme Risk":
        warnings.append("This stock may be too risky for a beginner")
    if len(warnings) == 0:
        return "No major risk warnings"
    return ", ".join(warnings) + "."


def get_recommendation(row):
    opportunity = row["opportunity_score"]
    risk = row["risk_score"]
    if opportunity >= 75 and risk <= 60:
        return "Strong Watchlist Candidate"
    elif opportunity >= 75 and risk > 60:
        return "High Risk Momentum Candidate"
    elif opportunity >= 50 and opportunity < 75:
        return "Watchlist Only"
    elif risk >= 80:
        return "Avoid / Too Risky"
    else:
        return "Needs More Data"


def get_recommendation_reason(row):
    rec = row["recommendation"]
    opp = round(row["opportunity_score"])
    risk = round(row["risk_score"])
    if rec == "Strong Watchlist Candidate":
        return f"Opportunity score of {opp} with manageable risk of {risk}. Worth watching closely."
    elif rec == "High Risk Momentum Candidate":
        return f"Opportunity score of {opp} but high risk of {risk}. Proceed with caution."
    elif rec == "Watchlist Only":
        return f"Moderate opportunity score of {opp}. Not strong enough yet to prioritize."
    elif rec == "Avoid / Too Risky":
        return f"Risk score of {risk} is too high. Not suitable for a beginner."
    else:
        return "Not enough data to make a confident recommendation."


def get_behavioral_signal(row):
    change = row["daily_change_pct"]
    rel_vol = row["relative_volume"]
    sentiment = row["sentiment_score"]
    if change >= 5 and rel_vol >= 2 and sentiment >= 60:
        return "FOMO Momentum"
    elif change >= 10 and rel_vol >= 3 and sentiment < 60:
        return "Hype Spike"
    elif change <= -5 and rel_vol >= 2:
        return "Fear Driven Selloff"
    elif change <= -5 and rel_vol < 1:
        return "Panic Reversal"
    elif abs(change) >= 15:
        return "Crowd Overreaction"
    elif abs(change) >= 3 and rel_vol < 1:
        return "Low Attention Opportunity"
    else:
        return "No Clear Pattern"


def get_behavioral_explanation(signal):
    explanations = {
        "FOMO Momentum": "Price and volume are rising together with positive news. Traders may be buying out of fear of missing out. Be cautious of chasing.",
        "Hype Spike": "Price spiked sharply on high volume but without strong news support. This may be driven by social media hype rather than fundamentals.",
        "Fear Driven Selloff": "Price is falling fast on high volume. Panic selling may be creating an overreaction. Wait for stabilization before considering.",
        "Panic Reversal": "Price dropped but volume is low, suggesting the selloff may be losing steam. Could be an early reversal signal.",
        "Crowd Overreaction": "Extreme price move detected. Crowds often overreact to news. The move may correct itself in the coming days.",
        "Low Attention Opportunity": "Price is moving but volume is low, meaning most traders haven't noticed yet. Lower risk but needs more confirmation.",
        "No Clear Pattern": "No strong behavioral signal detected. Monitor for developing patterns before acting."
    }
    return explanations.get(signal, "No explanation available.")


def get_bias_warning(signal):
    warnings = {
        "FOMO Momentum": "Do not chase after a large spike. High social attention can create emotional buying.",
        "Hype Spike": "Recent gains do not guarantee continuation. This move may reverse quickly.",
        "Fear Driven Selloff": "Do not panic sell. Fear can cause temporary overreactions in price.",
        "Panic Reversal": "Wait for confirmation before acting. One day of low volume is not enough signal.",
        "Crowd Overreaction": "Avoid following the crowd blindly. Extreme moves often correct themselves.",
        "Low Attention Opportunity": "Low volume means low liquidity. Be careful entering or exiting positions.",
        "No Clear Pattern": "No strong bias warning. Continue monitoring this stock."
    }
    return warnings.get(signal, "No bias warning available.")


def get_ai_explanation(row):
    ticker = row["ticker"]
    opportunity = round(row["opportunity_score"])
    risk = round(row["risk_score"])
    risk_cat = row["risk_category"]
    rec = row["recommendation"]
    signal = row["behavioral_signal"]
    change = row["daily_change_pct"]
    rel_vol = row["relative_volume"]
    news = row["news_catalyst"]
    sentiment = row["sentiment_score"]

    parts = []

    if rec == "Strong Watchlist Candidate":
        parts.append(f"{ticker} is showing strong signals worth monitoring closely.")
    elif rec == "High Risk Momentum Candidate":
        parts.append(f"{ticker} has momentum but comes with significant risk.")
    elif rec == "Watchlist Only":
        parts.append(f"{ticker} shows moderate interest but needs more confirmation.")
    elif rec == "Avoid / Too Risky":
        parts.append(f"{ticker} is flagged as too risky at this time.")
    else:
        parts.append(f"{ticker} does not have enough data for a confident assessment.")

    parts.append(f"It has an opportunity score of {opportunity}/100 and a risk score of {risk}/100 ({risk_cat}).")

    direction = "up" if change >= 0 else "down"
    parts.append(f"The price moved {direction} {abs(change)}% today with {rel_vol}x normal trading volume.")

    if signal != "No Clear Pattern":
        parts.append(f"The behavioral pattern suggests {signal.lower()}.")

    if news != "No news found":
        if sentiment >= 60:
            parts.append(f"Recent news appears positive: {news[:100]}...")
        elif sentiment <= 40:
            parts.append(f"Recent news appears negative: {news[:100]}...")
        else:
            parts.append(f"Recent news is neutral: {news[:100]}...")
    else:
        parts.append("No recent news catalyst was found for this stock.")

    parts.append("This is for educational purposes only and not financial advice.")

    return " ".join(parts)


# ============================================================
# STEP 1: CONNECT TO DATABASE AND LOAD TICKERS
# ============================================================

conn = sqlite3.connect("data/database.db")
cursor = conn.cursor()
today = date.today().isoformat()

tickers_df = pd.read_csv("data/tickers.csv")
ticker_list = tickers_df["ticker"].tolist()

print(f"Loading data for {len(ticker_list)} stocks...")
print("This may take 20-30 seconds. Please wait.")

# ============================================================
# STEP 2: FETCH DATA FOR EACH TICKER
# ============================================================

all_stocks = []

for ticker_symbol in ticker_list:
    print(f"  Fetching {ticker_symbol}...")
    try:
        stock = yf.Ticker(ticker_symbol)
        history = stock.history(period="5d")
        if history.empty:
            print(f"  WARNING: No data found for {ticker_symbol}, skipping.")
            continue
        latest = history.iloc[-1]
        previous = history.iloc[-2] if len(history) >= 2 else history.iloc[-1]
        current_price = round(latest["Close"], 2)
        previous_close = round(previous["Close"], 2)
        todays_volume = int(latest["Volume"])
        if previous_close != 0:
            daily_change_pct = round(((current_price - previous_close) / previous_close) * 100, 2)
        else:
            daily_change_pct = 0.0
        average_volume = int(history["Volume"].mean())
        if average_volume != 0:
            relative_volume = round(todays_volume / average_volume, 2)
        else:
            relative_volume = 0.0
        history_52w = stock.history(period="1y")
        week52_high = round(history_52w["High"].max(), 2)
        week52_low = round(history_52w["Low"].min(), 2)
        match = tickers_df[tickers_df["ticker"] == ticker_symbol].iloc[0]
        company_name = match["company_name"]
        sector = match["sector"]
        volatility_score = round(history["Close"].pct_change().std() * 100, 2)
        news_catalyst, sentiment_score = get_news(ticker_symbol)
        row = {
            "ticker": ticker_symbol,
            "company_name": company_name,
            "sector": sector,
            "price": current_price,
            "previous_close": previous_close,
            "daily_change_pct": daily_change_pct,
            "volume": todays_volume,
            "average_volume": average_volume,
            "relative_volume": relative_volume,
            "week52_high": week52_high,
            "week52_low": week52_low,
            "sentiment_score": sentiment_score,
            "volatility_score": volatility_score,
            "news_catalyst": news_catalyst
        }
        all_stocks.append(row)
    except Exception as error:
        print(f"  ERROR with {ticker_symbol}: {error}")
        continue

# ============================================================
# STEP 3: CALCULATE ALL SCORES
# ============================================================

results_df = pd.DataFrame(all_stocks)

results_df["relative_volume_score"] = results_df["relative_volume"].apply(lambda rv: clamp(rv * 25))
results_df["momentum_score"] = results_df["daily_change_pct"].apply(lambda change: clamp(50 + (change * 5)))
results_df["liquidity_score"] = results_df["volume"].apply(lambda vol: clamp(vol / 100000))
results_df["price_movement_score"] = results_df["daily_change_pct"].apply(lambda change: clamp(abs(change) * 10))
results_df["catalyst_score"] = results_df["sentiment_score"].apply(lambda s: clamp(s))

results_df["opportunity_score"] = results_df.apply(
    lambda row: round(
        (row["relative_volume_score"] * 0.30) +
        (row["momentum_score"] * 0.25) +
        (row["liquidity_score"] * 0.20) +
        (row["price_movement_score"] * 0.15) +
        (row["catalyst_score"] * 0.10), 1
    ), axis=1
)

results_df["score_explanation"] = results_df.apply(explain_score, axis=1)
results_df = results_df.sort_values("opportunity_score", ascending=False)
results_df["rank"] = range(1, len(results_df) + 1)

results_df["volatility_risk"] = results_df["volatility_score"].apply(lambda v: clamp(v * 2))
results_df["liquidity_risk"] = results_df["volume"].apply(lambda v: clamp(100 - (v / 100000)))
results_df["spike_risk"] = results_df["daily_change_pct"].apply(lambda change: clamp(abs(change) * 3))
results_df["missing_data_risk"] = results_df["news_catalyst"].apply(lambda v: 50 if v == "N/A" else 0)

results_df["risk_score"] = results_df.apply(
    lambda row: round(
        (row["volatility_risk"] * 0.35) +
        (row["liquidity_risk"] * 0.30) +
        (row["spike_risk"] * 0.25) +
        (row["missing_data_risk"] * 0.10), 1
    ), axis=1
)

results_df["risk_category"] = results_df["risk_score"].apply(get_risk_category)
results_df["risk_warning"] = results_df.apply(get_risk_warning, axis=1)
results_df["recommendation"] = results_df.apply(get_recommendation, axis=1)
results_df["recommendation_reason"] = results_df.apply(get_recommendation_reason, axis=1)
results_df["behavioral_signal"] = results_df.apply(get_behavioral_signal, axis=1)
results_df["behavioral_explanation"] = results_df["behavioral_signal"].apply(get_behavioral_explanation)
results_df["bias_warning"] = results_df["behavioral_signal"].apply(get_bias_warning)
results_df["ai_explanation"] = results_df.apply(get_ai_explanation, axis=1)

# ============================================================
# STEP 4: SAVE TO DATABASE
# ============================================================

for index, row in results_df.iterrows():
    cursor.execute("""
        INSERT OR IGNORE INTO stocks (ticker, company_name, sector)
        VALUES (?, ?, ?)
    """, (row["ticker"], row["company_name"], row["sector"]))
    cursor.execute("""
        INSERT OR IGNORE INTO prices (date, ticker, price, daily_change_pct, volume, relative_volume)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (today, row["ticker"], row["price"], row["daily_change_pct"], row["volume"], row["relative_volume"]))
    cursor.execute("""
        INSERT OR IGNORE INTO score_history (date, ticker, opportunity_score, risk_score, relative_volume_score, momentum_score, liquidity_score, price_movement_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (today, row["ticker"], row["opportunity_score"], row["risk_score"], row["relative_volume_score"], row["momentum_score"], row["liquidity_score"], row["price_movement_score"]))
    cursor.execute("""
        INSERT OR IGNORE INTO recommendations (date, ticker, recommendation, recommendation_reason, opportunity_score, risk_score, risk_category)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (today, row["ticker"], row["recommendation"], row["recommendation_reason"], row["opportunity_score"], row["risk_score"], row["risk_category"]))

conn.commit()
conn.close()
print("Data saved to database successfully!")

# ============================================================
# STEP 5: SAVE TO CSV
# ============================================================

if len(all_stocks) == 0:
    print("No data was collected. Check your internet connection.")
else:
    results_df.to_csv("data/daily_scan.csv", index=False)
    print(f"\nDone! Saved {len(all_stocks)} stocks to data/daily_scan.csv")
    print(results_df[["ticker", "price", "daily_change_pct", "behavioral_signal", "ai_explanation"]].to_string())