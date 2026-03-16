
'''
    US Stock historical data downloader 

    Downloads historical tick data for a given list of stock tickers from the AlphaVantage API (https://www.alphavantage.co/documentation/)
    using the FREE slice-based intraday endpoint (2 years of 1-minute data).

    --- Requires a free API Key (https://www.alphavantage.co/support/#api-key)

    This version preserves the structure and flow of my original downloader that stopped working after
    they began requiring a paid subscription.
'''

import os
import requests
from datetime import datetime


# ---------------- CONFIGURATION ---------------- #

API_KEY = "YOUR_FREE_API_KEY_HERE"
API_URL = "https://www.alphavantage.co/query"

INTERVAL = "1min"
FUNCTION = "TIME_SERIES_INTRADAY_EXTENDED"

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


def generate_slice_list():
    """
    Generate the 24 free slices:
    year1month1 ... year1month12
    year2month1 ... year2month12
    """
    slices = []
    for year in (1, 2):
        for month in range(1, 13):
            slices.append(f"year{year}month{month}")
    return slices


def download_slice(ticker, slice_name):
    """ Download one slice (1 month) of 1-minute data for a ticker """
    params = {
        "apikey": API_KEY,
        "function": FUNCTION,
        "symbol": ticker,
        "interval": INTERVAL,
        "slice": slice_name,
        "adjusted": "false",
        "datatype": "csv"
    }

    response = requests.get(API_URL, params=params)
    response.raise_for_status()
    return response.text  # CSV text


def save_slice_data(ticker, slice_name, csv_text):
    """ Save CSV data to Data/TICKER/yearXmonthY.csv """
    ticker_dir = os.path.join(DATA_DIR, ticker)
    ensure_directory(ticker_dir)

    filepath = os.path.join(ticker_dir, f"{slice_name}.csv")
    with open(filepath, "w") as f:
        f.write(csv_text)


def main():
    # Load tickers from txt file
    tickers = load_tickers(TICKER_FILE)

    # Ensure Data directory exists
    ensure_directory(DATA_DIR)

    # Generate list of slices (24 total)
    slices = generate_slice_list()

    print(f"Downloading {INTERVAL} data (2 years, {len(slices)} slices per ticker)")

    # Loop through tickers and slices
    for ticker in tickers:
        print(f"\n===== {ticker} =====")

        for slice_name in slices:
            ticker_dir = os.path.join(DATA_DIR, ticker)
            filepath = os.path.join(ticker_dir, f"{slice_name}.csv")

            # Skip if already downloaded
            if os.path.exists(filepath):
                print(f"{ticker} {slice_name} already exists, skipping.")
                continue

            print(f"Downloading {ticker} {slice_name} ...", end=" ")

            try:
                csv_text = download_slice(ticker, slice_name)
                save_slice_data(ticker, slice_name, csv_text)
                print("OK")
            except Exception as e:
                print(f"FAILED ({e})")

    print("\nAll downloads complete.\n")


if __name__ == "__main__":
    main()
    