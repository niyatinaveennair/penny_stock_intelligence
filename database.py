import sqlite3
import pandas as pd
from datetime import date

conn = sqlite3.connect("data/database.db")
cursor = conn.cursor()

# Create the stocks table
# This stores basic info about each stock
# "IF NOT EXISTS" means don't crash if the table already exists
cursor.execute("""
    CREATE TABLE IF NOT EXISTS stocks (
        ticker TEXT PRIMARY KEY,
        company_name TEXT,
        sector TEXT
    )
""")



cursor.execute("""
    CREATE TABLE IF NOT EXISTS prices (
        date TEXT,
        ticker TEXT,
        price TEXT,
        daily_change_pct TEXT,
        volume TEXT,
        relative_volume TEXT
    )
""")

cursor.execute("""
    CREATE TABLE IF NOT EXISTS recommendations (
        date TEXT,
        ticker TEXT,
        recommendation TEXT,
        recommendation_reason TEXT,
        opportunity_score TEXT,
        risk_score TEXT,
        risk_category TEXT
    )
""")

cursor.execute("""
    CREATE TABLE IF NOT EXISTS score_history (
        date TEXT,
        ticker TEXT,
        opportunity_score TEXT,
        risk_score TEXT,
        relative_volume_score TEXT,
        momentum_score TEXT,
        liquidity_score TEXT,
        price_movement_score TEXT
    )
""")

cursor.execute("""
    CREATE TABLE IF NOT EXISTS outcomes (
        date TEXT,
        ticker TEXT,
        original_price TEXT,
        current_price TEXT,
        return_1day TEXT,
        return_3day TEXT,
        return_5day TEXT,
        outcome_category TEXT
    )
""")

cursor.execute("""
    CREATE TABLE IF NOT EXISTS paper_trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT,
        ticker TEXT,
        action TEXT,
        price REAL,
        shares REAL,
        total_value REAL,
        balance_after REAL
    )
""")

# Save everything to the database file
conn.commit()
conn.close()

print("Database created successfully!")