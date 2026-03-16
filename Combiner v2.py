
"""
More Robust Data Combiner Utility (Polars-based)

- Scans the 'Data' directory
- For each ticker subdirectory:
    - Loads all CSV/JSON files (Alpha Vantage style)
    - Validates structure and schema
    - Enforces types using Polars
    - Sorts chronologically and drops duplicates
    - Preserves basic metadata
    - Exports to CSV / JSON / Parquet / DuckDB / SQLite

Meant to be run AFTER the downloader has completed.
"""

import os
import json
import logging
from datetime import datetime

import polars as pl

try:
    import duckdb
except ImportError:
    duckdb = None

import sqlite3



# ---------------- CONFIGURATION ---------------- #

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "Data")

# Choose one or more output formats
OUTPUT_FORMATS = ["csv", "json", "parquet", "duckdb", "sqlite"]

# DuckDB / SQLite filenames (created in BASE_DIR)
DUCKDB_FILE = os.path.join(BASE_DIR, "market_data.duckdb")
SQLITE_FILE = os.path.join(BASE_DIR, "market_data.sqlite")

# Expected schema
SCHEMA = {
    "timestamp": pl.Datetime,
    "open": pl.Float64,
    "high": pl.Float64,
    "low": pl.Float64,
    "close": pl.Float64,
    "volume": pl.Int64,
}

REQUIRED_COLUMNS = list(SCHEMA.keys())

LOG_LEVEL = logging.INFO



# ------------------------------------------------ #

def setup_logging():
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def ensure_data_directory():
    if not os.path.exists(DATA_DIR):
        raise FileNotFoundError(f"'Data' directory not found at: {DATA_DIR}")


def list_ticker_dirs():
    for name in os.listdir(DATA_DIR):
        path = os.path.join(DATA_DIR, name)
        if os.path.isdir(path):
            yield name, path


def load_csv_polars(filepath: str) -> pl.DataFrame | None:
    try:
        if os.path.getsize(filepath) == 0:
            logging.warning(f"Empty file skipped: {filepath}")
            return None

        df = pl.read_csv(filepath)
        if df.height == 0:
            logging.warning(f"No data in CSV file: {filepath}")
            return None

        return df

    except Exception as e:
        logging.error(f"Failed to load CSV {filepath}: {e}")
        return None


def load_json_polars(filepath: str) -> pl.DataFrame | None:
    try:
        if os.path.getsize(filepath) == 0:
            logging.warning(f"Empty file skipped: {filepath}")
            return None

        with open(filepath, "r") as f:
            data = json.load(f)

        # Alpha Vantage premium JSON format
        if "Time Series (1min)" not in data:
            logging.warning(f"JSON missing expected structure: {filepath}")
            return None

        ts = data["Time Series (1min)"]
        rows = []
        for timestamp, values in ts.items():
            rows.append(
                {
                    "timestamp": timestamp,
                    "open": values.get("1. open"),
                    "high": values.get("2. high"),
                    "low": values.get("3. low"),
                    "close": values.get("4. close"),
                    "volume": values.get("5. volume"),
                }
            )

        if not rows:
            logging.warning(f"No time series data in JSON: {filepath}")
            return None

        df = pl.DataFrame(rows)
        return df

    except Exception as e:
        logging.error(f"Failed to load JSON {filepath}: {e}")
        return None


def normalize_and_enforce_schema(df: pl.DataFrame) -> pl.DataFrame | None:
    try:
        # Ensure required columns exist
        missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
        if missing:
            logging.warning(f"Missing columns {missing}, skipping frame")
            return None

        # Cast types
        df = df.with_columns(
            [
                pl.col("timestamp").str.strptime(pl.Datetime, strict=False),
                pl.col("open").cast(pl.Float64, strict=False),
                pl.col("high").cast(pl.Float64, strict=False),
                pl.col("low").cast(pl.Float64, strict=False),
                pl.col("close").cast(pl.Float64, strict=False),
                pl.col("volume").cast(pl.Int64, strict=False),
            ]
        )

        # Drop rows with null timestamp
        df = df.drop_nulls(subset=["timestamp"])

        # Enforce final schema (will error if incompatible)
        df = df.select([pl.col(c).cast(SCHEMA[c]) for c in REQUIRED_COLUMNS])

        return df

    except Exception as e:
        logging.error(f"Failed to normalize/enforce schema: {e}")
        return None


def combine_ticker_data(ticker: str, ticker_dir: str) -> tuple[pl.DataFrame | None, dict]:
    logging.info(f"Processing ticker: {ticker}")
    frames: list[pl.DataFrame] = []
    metadata = {
        "ticker": ticker,
        "source_dir": ticker_dir,
        "files_processed": [],
        "rows_before_combine": 0,
        "rows_after_combine": 0,
        "created_at": datetime.utcnow().isoformat() + "Z",
    }

    for filename in os.listdir(ticker_dir):
        filepath = os.path.join(ticker_dir, filename)

        if not os.path.isfile(filepath):
            continue

        if filename.endswith(".csv"):
            df = load_csv_polars(filepath)
        elif filename.endswith(".json"):
            df = load_json_polars(filepath)
        else:
            continue

        if df is None:
            continue

        df = normalize_and_enforce_schema(df)
        if df is None:
            continue

        frames.append(df)
        metadata["files_processed"].append(filename)
        metadata["rows_before_combine"] += df.height

    if not frames:
        logging.warning(f"No valid data found for ticker {ticker}")
        return None, metadata

    combined = pl.concat(frames, how="vertical_relaxed")

    # Sort + dedupe
    combined = combined.sort("timestamp")
    combined = combined.unique(subset=["timestamp"], keep="last")

    metadata["rows_after_combine"] = combined.height

    return combined, metadata


def export_to_csv(df: pl.DataFrame, path: str):
    df.write_csv(path)
    logging.info(f"Saved CSV: {path}")


def export_to_json(df: pl.DataFrame, path: str):
    # Records orientation
    records = df.to_dicts()
    with open(path, "w") as f:
        json.dump(records, f, indent=2)
    logging.info(f"Saved JSON: {path}")


def export_to_parquet(df: pl.DataFrame, path: str):
    df.write_parquet(path)
    logging.info(f"Saved Parquet: {path}")


def export_to_duckdb(df: pl.DataFrame, ticker: str):
    if duckdb is None:
        logging.warning("duckdb not installed; skipping DuckDB export")
        return

    con = duckdb.connect(DUCKDB_FILE)
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS market;")
        con.execute(
            f"CREATE TABLE IF NOT EXISTS market.{ticker} AS SELECT * FROM df LIMIT 0;"
        )
        con.execute(f"INSERT INTO market.{ticker} SELECT * FROM df;")
        logging.info(f"Inserted {df.height} rows into DuckDB table market.{ticker}")
    finally:
        con.close()


def export_to_sqlite(df: pl.DataFrame, ticker: str):
    conn = sqlite3.connect(SQLITE_FILE)
    try:
        df_pandas = df.to_pandas()
        df_pandas.to_sql(
            name=ticker,
            con=conn,
            if_exists="append",
            index=False,
        )
        logging.info(f"Inserted {df.height} rows into SQLite table {ticker}")
    finally:
        conn.close()


def save_metadata(metadata: dict, ticker_dir: str, ticker: str):
    path = os.path.join(ticker_dir, f"{ticker}_combined_metadata.json")
    try:
        with open(path, "w") as f:
            json.dump(metadata, f, indent=2)
        logging.info(f"Saved metadata: {path}")
    except Exception as e:
        logging.error(f"Failed to save metadata: {e}")


def export_all_formats(df: pl.DataFrame, ticker: str, ticker_dir: str, metadata: dict):
    base_path = os.path.join(ticker_dir, f"{ticker}_combined")

    if "csv" in OUTPUT_FORMATS:
        export_to_csv(df, base_path + ".csv")

    if "json" in OUTPUT_FORMATS:
        export_to_json(df, base_path + ".json")

    if "parquet" in OUTPUT_FORMATS:
        export_to_parquet(df, base_path + ".parquet")

    if "duckdb" in OUTPUT_FORMATS:
        export_to_duckdb(df, ticker)

    if "sqlite" in OUTPUT_FORMATS:
        export_to_sqlite(df, ticker)

    save_metadata(metadata, ticker_dir, ticker)


def main():
    setup_logging()
    ensure_data_directory()

    for ticker, ticker_dir in list_ticker_dirs():
        df, metadata = combine_ticker_data(ticker, ticker_dir)
        if df is None:
            continue
        export_all_formats(df, ticker, ticker_dir, metadata)

    logging.info("All combining operations complete.")


if __name__ == "__main__":
    main()
