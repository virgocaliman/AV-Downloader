
"""
Polars-Based Data Combiner (Config-Driven)

Updated to read settings from 'config.yaml', loads CSV/JSON files from the 'Data' directory,
validates and enforces schema, combines and sorts data, removes duplicates, preserves metadata, 
and can export to multiple formats (CSV, JSON, Parquet, DuckDB, SQLite).

Meant to be run AFTER the downloader has completed.
"""


import os
import json
import logging
from datetime import datetime

import polars as pl
import yaml

# Optional dependencies
try:
    import duckdb
except ImportError:
    duckdb = None

import sqlite3



# ============================================================
# CONFIG LOADING
# ============================================================

def load_config(path="config.yaml"):
    with open(path, "r") as f:
        return yaml.safe_load(f)



# ============================================================
# LOGGING SETUP
# ============================================================

def setup_logging(config):
    level = getattr(logging, config["logging"]["level"].upper(), logging.INFO)

    if config["logging"]["to_file"]:
        logging.basicConfig(
            filename="combiner.log",
            level=level,
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    else:
        logging.basicConfig(
            level=level,
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )



# ============================================================
# FILE LOADING HELPERS
# ============================================================

def load_csv(filepath):
    try:
        if os.path.getsize(filepath) == 0:
            logging.warning(f"Empty CSV skipped: {filepath}")
            return None

        df = pl.read_csv(filepath)
        if df.height == 0:
            logging.warning(f"No data in CSV: {filepath}")
            return None

        return df

    except Exception as e:
        logging.error(f"Failed to load CSV {filepath}: {e}")
        return None


def load_json(filepath):
    try:
        if os.path.getsize(filepath) == 0:
            logging.warning(f"Empty JSON skipped: {filepath}")
            return None

        with open(filepath, "r") as f:
            data = json.load(f)

        if "Time Series (1min)" not in data:
            logging.warning(f"JSON missing expected structure: {filepath}")
            return None

        rows = []
        for ts, values in data["Time Series (1min)"].items():
            rows.append({
                "timestamp": ts,
                "open": values.get("1. open"),
                "high": values.get("2. high"),
                "low": values.get("3. low"),
                "close": values.get("4. close"),
                "volume": values.get("5. volume"),
            })

        return pl.DataFrame(rows)

    except Exception as e:
        logging.error(f"Failed to load JSON {filepath}: {e}")
        return None



# ============================================================
# SCHEMA ENFORCEMENT
# ============================================================

def enforce_schema(df, schema, config):
    try:
        # Ensure required columns exist
        missing = [col for col in schema if col not in df.columns]
        if missing:
            logging.warning(f"Missing columns {missing}, skipping frame")
            return None

        # Cast types
        df = df.with_columns([
            pl.col("timestamp").str.strptime(pl.Datetime, strict=False),
            pl.col("open").cast(pl.Float64, strict=False),
            pl.col("high").cast(pl.Float64, strict=False),
            pl.col("low").cast(pl.Float64, strict=False),
            pl.col("close").cast(pl.Float64, strict=False),
            pl.col("volume").cast(pl.Int64, strict=False),
        ])

        # Drop invalid rows if configured
        if config["validation"]["drop_invalid_rows"]:
            df = df.drop_nulls(subset=["timestamp"])

        return df

    except Exception as e:
        logging.error(f"Schema enforcement failed: {e}")
        return None



# ============================================================
# COMBINE TICKER DATA
# ============================================================

def combine_ticker(ticker, ticker_dir, config):
    logging.info(f"Processing ticker: {ticker}")

    frames = []
    metadata = {
        "ticker": ticker,
        "source_dir": ticker_dir,
        "files_processed": [],
        "rows_before": 0,
        "rows_after": 0,
        "created_at": datetime.utcnow().isoformat() + "Z",
    }

    schema = config["schema"]

    for filename in os.listdir(ticker_dir):
        filepath = os.path.join(ticker_dir, filename)

        if filename.endswith(".csv"):
            df = load_csv(filepath)
        elif filename.endswith(".json"):
            df = load_json(filepath)
        else:
            continue

        if df is None:
            continue

        df = enforce_schema(df, schema, config)
        if df is None:
            continue

        frames.append(df)
        metadata["files_processed"].append(filename)
        metadata["rows_before"] += df.height

    if not frames:
        logging.warning(f"No valid data for {ticker}")
        return None, metadata

    combined = pl.concat(frames, how="vertical_relaxed")
    combined = combined.sort("timestamp")
    combined = combined.unique(subset=["timestamp"], keep="last")

    metadata["rows_after"] = combined.height

    return combined, metadata



# ============================================================
# EXPORT FUNCTIONS
# ============================================================

def export_csv(df, path):
    df.write_csv(path)
    logging.info(f"Saved CSV: {path}")


def export_json(df, path):
    with open(path, "w") as f:
        json.dump(df.to_dicts(), f, indent=2)
    logging.info(f"Saved JSON: {path}")


def export_parquet(df, path):
    df.write_parquet(path)
    logging.info(f"Saved Parquet: {path}")


def export_duckdb(df, ticker, db_path):
    if duckdb is None:
        logging.warning("DuckDB not installed; skipping")
        return

    con = duckdb.connect(db_path)
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS market;")
        con.execute(f"CREATE TABLE IF NOT EXISTS market.{ticker} AS SELECT * FROM df LIMIT 0;")
        con.execute(f"INSERT INTO market.{ticker} SELECT * FROM df;")
        logging.info(f"Inserted {df.height} rows into DuckDB table market.{ticker}")
    finally:
        con.close()


def export_sqlite(df, ticker, db_path):
    conn = sqlite3.connect(db_path)
    try:
        df.to_pandas().to_sql(ticker, conn, if_exists="append", index=False)
        logging.info(f"Inserted {df.height} rows into SQLite table {ticker}")
    finally:
        conn.close()


def save_metadata(metadata, path):
    with open(path, "w") as f:
        json.dump(metadata, f, indent=2)
    logging.info(f"Saved metadata: {path}")



# ============================================================
# MAIN PIPELINE
# ============================================================

def main():
    config = load_config()
    setup_logging(config)

    data_dir = config["data_dir"]
    tickers = config["tickers"]

    if tickers == "all":
        tickers = [d for d in os.listdir(data_dir) if os.path.isdir(os.path.join(data_dir, d))]

    for ticker in tickers:
        ticker_dir = os.path.join(data_dir, ticker)

        df, metadata = combine_ticker(ticker, ticker_dir, config)
        if df is None:
            continue

        # Determine output directory
        if config["export"]["save_in_ticker_dir"]:
            out_dir = ticker_dir
        else:
            out_dir = config["export"]["output_dir"]
            os.makedirs(out_dir, exist_ok=True)

        base = os.path.join(out_dir, f"{ticker}_combined")

        # Export formats
        formats = config["output_formats"]

        if "csv" in formats:
            export_csv(df, base + ".csv")

        if "json" in formats:
            export_json(df, base + ".json")

        if "parquet" in formats:
            export_parquet(df, base + ".parquet")

        if "duckdb" in formats:
            export_duckdb(df, ticker, "market_data.duckdb")

        if "sqlite" in formats:
            export_sqlite(df, ticker, "market_data.sqlite")

        # Metadata
        if config["metadata"]["enabled"]:
            save_metadata(metadata, base + "_metadata.json")

    logging.info("Combining complete.")


if __name__ == "__main__":
    main()

