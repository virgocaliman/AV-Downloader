
"""
Data Combiner Utility

This script scans the 'Data' directory, loads all CSV/JSON files for each ticker,
combines them into a single Pandas DataFrame, sorts chronologically, removes duplicates,
type-casts columns, and exports the result as either CSV or JSON (dealers choice).
The end result being a single file build from all of the segments downloaded that has
been sorted and preliminarilly prepped for analysis.

Meant to be run AFTER the downloader has completed.
"""

import os
import json
import pandas as pd



# ---------------- CONFIGURATION ---------------- #

# Choose output format: "csv" or "json"
OUTPUT_FORMAT = "csv"
# OUTPUT_FORMAT = "json"

# Expected columns for OHLCV data
REQUIRED_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "Data")



# ------------------------------------------------ #

def ensure_data_directory():
    if not os.path.exists(DATA_DIR):
        raise FileNotFoundError(f"'Data' directory not found at: {DATA_DIR}")


def load_csv_file(filepath):
    """Load a CSV file with basic validation."""
    try:
        if os.path.getsize(filepath) == 0:
            print(f"  [WARN] Empty file skipped: {filepath}")
            return None

        df = pd.read_csv(filepath)

        if df.empty:
            print(f"  [WARN] No data in file: {filepath}")
            return None

        return df

    except Exception as e:
        print(f"  [ERROR] Failed to load CSV {filepath}: {e}")
        return None


def load_json_file(filepath):
    """Load a JSON file and convert to DataFrame."""
    try:
        if os.path.getsize(filepath) == 0:
            print(f"  [WARN] Empty file skipped: {filepath}")
            return None

        with open(filepath, "r") as f:
            data = json.load(f)

        # Premium JSON format
        if "Time Series (1min)" not in data:
            print(f"  [WARN] JSON missing expected structure: {filepath}")
            return None

        ts = data["Time Series (1min)"]

        rows = []
        for timestamp, values in ts.items():
            rows.append({
                "timestamp": timestamp,
                "open": values.get("1. open"),
                "high": values.get("2. high"),
                "low": values.get("3. low"),
                "close": values.get("4. close"),
                "volume": values.get("5. volume")
            })

        df = pd.DataFrame(rows)
        return df

    except Exception as e:
        print(f"  [ERROR] Failed to load JSON {filepath}: {e}")
        return None


def normalize_dataframe(df):
    """Type-cast columns and validate structure."""
    try:
        # Ensure required columns exist
        missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
        if missing:
            print(f"  [WARN] Missing columns {missing}, skipping file")
            return None

        # Convert timestamp
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")

        # Convert numeric columns
        for col in ["open", "high", "low", "close"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df["volume"] = pd.to_numeric(df["volume"], errors="coerce").astype("Int64")

        # Drop rows with invalid timestamps
        df = df.dropna(subset=["timestamp"])

        return df

    except Exception as e:
        print(f"  [ERROR] Failed to normalize DataFrame: {e}")
        return None


def combine_ticker_data(ticker_dir):
    """Load and combine all CSV/JSON files for a single ticker."""
    print(f"\n=== Processing {os.path.basename(ticker_dir)} ===")

    dfs = []

    for filename in os.listdir(ticker_dir):
        filepath = os.path.join(ticker_dir, filename)

        if filename.endswith(".csv"):
            df = load_csv_file(filepath)
        elif filename.endswith(".json"):
            df = load_json_file(filepath)
        else:
            continue

        if df is None:
            continue

        df = normalize_dataframe(df)
        if df is not None:
            dfs.append(df)

    if not dfs:
        print("  [WARN] No valid data found for this ticker.")
        return None

    # Combine
    combined = pd.concat(dfs, ignore_index=True)

    # Sort + dedupe
    combined = combined.sort_values("timestamp")
    combined = combined.drop_duplicates(subset=["timestamp"])

    return combined


def export_combined(ticker, df, ticker_dir):
    """Export combined DataFrame in chosen format."""
    output_path = os.path.join(ticker_dir, f"{ticker}_combined.{OUTPUT_FORMAT}")

    try:
        if OUTPUT_FORMAT == "csv":
            df.to_csv(output_path, index=False)
        elif OUTPUT_FORMAT == "json":
            df.to_json(output_path, orient="records", indent=2)
        else:
            print(f"  [ERROR] Unsupported format: {OUTPUT_FORMAT}")
            return

        print(f"  [OK] Saved combined file: {output_path}")

    except Exception as e:
        print(f"  [ERROR] Failed to save output: {e}")


def main():
    ensure_data_directory()

    # Iterate through each ticker directory
    for ticker in os.listdir(DATA_DIR):
        ticker_dir = os.path.join(DATA_DIR, ticker)

        if not os.path.isdir(ticker_dir):
            continue

        df = combine_ticker_data(ticker_dir)
        if df is not None:
            export_combined(ticker, df, ticker_dir)

    print("\nAll combining operations complete.\n")


if __name__ == "__main__":
    main()
