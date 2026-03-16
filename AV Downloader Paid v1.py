
'''
    US Stock historical data downloader

    Downloads historical tick data for a given list of stock tickers from the AlphaVantage API from start_date 
    to end_date and saves locally in JSON for later analysis.

    --- This tool requires a paid API Key (https://www.alphavantage.co/premium/)

'''

import os
import requests
import json
from datetime import datetime, timedelta


# ---------------- CONFIGURATION ---------------- #

API_KEY = "39YXNDFI2MXWWRKQ"
API_URL = "https://www.alphavantage.co/query"

START_DATE = datetime(2025, 1, 1)       # earliest month to download
STOP_DATE  = datetime(2025, 12, 1)      # latest month to download

INTERVAL = "1min"
FUNCTION = "TIME_SERIES_INTRADAY"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TICKER_FILE = os.path.join(BASE_DIR, "Ticker List.txt")
DATA_DIR = os.path.join(BASE_DIR, "Data")


# ------------------------------------------------ #


def load_tickers(filename):
    """ Load tickers from a txt file (one per line) """
    if not os.path.exists(filename):
        raise FileNotFoundError(f"Ticker file '{filename}' not found")

    with open(filename, "r") as f:
        tickers = [line.strip() for line in f if line.strip()]

    return tickers


def ensure_directory(path):
    """ Test if repository directory exists, create if it doesn't """
    if not os.path.exists(path):
        os.makedirs(path)


def generate_month_list(start_date, stop_date):
    """ Generate YYYY-MM strings from start_date to stop_date """
    months = []
    current = datetime(start_date.year, start_date.month, 1)
    end = datetime(stop_date.year, stop_date.month, 1)

    while current <= end:
        months.append(current.strftime("%Y-%m"))
        # Move to next month
        next_month = current.replace(day=28) + timedelta(days=4)
        current = next_month.replace(day=1)

    return months


def download_month(ticker, month):
    """ Download one month of 1-minute data for a ticker """
    params = {
        "apikey": API_KEY,
        "function": FUNCTION,
        "interval": INTERVAL,
        "symbol": ticker,
        "month": month,
        "outputsize": "full",
        "datatype": "json"
    }

    response = requests.get(API_URL, params=params)
    response.raise_for_status()
    return response.json()


def save_month_data(ticker, month, data):
    """ Save JSON data to Data/TICKER/YYYY-MM.json """
    ticker_dir = os.path.join(DATA_DIR, ticker)
    ensure_directory(ticker_dir)

    filepath = os.path.join(ticker_dir, f"{month}.json")
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)


def main():
    # Load tickers from txt file
    tickers = load_tickers(TICKER_FILE)

    # Ensure Data directory exists
    ensure_directory(DATA_DIR)

    # Generate list of months to be downloaded
    months = generate_month_list(START_DATE, STOP_DATE)

    print(f"Downloading {INTERVAL} data from {months[0]} to {months[-1]}")

    # Loop through tickers and months
    for ticker in tickers:
        print(f"\n===== {ticker} =====")

        for month in months:
            ticker_dir = os.path.join(DATA_DIR, ticker)
            filepath = os.path.join(ticker_dir, f"{month}.json")

            # Skip if already downloaded
            if os.path.exists(filepath):
                print(f"{ticker} {month} already exists, skipping.")
                continue

            print(f"Downloading {ticker} {month} ...", end=" ")

            try:
                data = download_month(ticker, month)
                save_month_data(ticker, month, data)
                print("OK")
            except Exception as e:
                print(f"FAILED ({e})")

    print("\nAll downloads complete.\n")


if __name__ == "__main__":
    main()
