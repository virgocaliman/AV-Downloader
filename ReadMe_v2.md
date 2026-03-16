
📘 Alpha Vantage Intraday Market Data Pipeline

A modular, fault‑tolerant downloader + combiner for accumulating deep intraday OHLCV data.
This project provides a clean, extensible, and production‑inspired pipeline for downloading, validating, and combining 1‑minute intraday historical market data from Alpha Vantage.

It includes:
- Both free and premium API downloaders capable of retrieving years to decades of 1‑minute candles
- A config‑driven Polars combiner with schema enforcement, validation, metadata, and multi‑format export
- A modular architecture designed for clarity, and portability
Perfect for quantitative research, backtesting, and long‑horizon intraday analysis.

🚀 Project Overview
This repository contains two major components:
1. Downloader (later AV updated their access structure so had to rebuild to accomodate)
Downloads 1‑minute OHLCV data using Alpha Vantage’s API, saving each month as a separate JSON file for maximum fault tolerance.
2. Combiner (later I expanded and upgraded the combiner to support multiple export formats and QOL improvements)
Reads raw monthly files, validates and enforces schema, merges them into a continuous dataset, and exports to multiple formats (CSV, JSON, Parquet, DuckDB, SQLite) — all driven by a clean config.yaml.

📁 Directory Structure
project/
│
├── downloader.py
├── combiner.py
├── config.yaml
│
├── tickers.txt
│
├── Data/
│   ├── SPY/
│   │   ├── 2004-01.json
│   │   ├── 2004-02.json
│   │   └── ...
│   └── QQQ/
│       ├── 2004-01.json
│       └── ...
│
└── Combined/   (optional central output directory)



---------------------------------------------
📥 Premium Intraday Downloader
---------------------------------------------
The downloader retrieves 1‑minute intraday candles using Alpha Vantage’s month=YYYY-MM endpoint.
    With a paid subscription, this allows downloading years or decades of intraday history.
⭐ Features
- Downloads 1‑minute OHLCV data
- Supports arbitrary date ranges
- Retrieves data one month at a time
- Saves each month as a separate JSON file
- Automatically creates a clean directory structure
- Skips already‑downloaded months (resume‑safe)
- Anchors all paths to the script directory for portability
Example output:
Data/
└── SPY/
    ├── 2004-01.json
    ├── 2004-02.json
    ├── 2004-03.json
    └── ...



🧩 Requirements
- Python 3.8+
- requests
- Alpha Vantage premium API key
Install dependencies:
pip install requests



📝 Setup
1. Get a premium API key
Required for the month‑based intraday endpoint.
2. Create tickers.txt
One ticker per line:
SPY
QQQ
AAPL
MSFT
TSLA


3. Configure the downloader
Inside downloader.py:
API_KEY = "YOUR_API_KEY"
START_DATE = datetime(2004, 1, 1)
STOP_DATE  = datetime(2024, 12, 1)



▶️ Running the Downloader
python downloader.py


The script will:
- Load tickers
- Generate all months between the date range
- Download each month
- Save each month as JSON
- Skip existing files
If the script stops mid‑run, simply run it again.

---------------------------------------------
🧮 Polars‑Based Combiner (Config‑Driven)
---------------------------------------------
The combiner reads raw monthly files, validates them, enforces schema, merges them, and exports to multiple formats — all controlled by a clean YAML config.
This is the “professional” part of the project.

⭐ Features
- Polars for high‑performance columnar processing
- Config‑driven architecture (config.yaml)
- Schema enforcement (timestamp, open, high, low, close, volume)
- Validation options (drop invalid rows, require schema, etc.)
- Graceful error handling
- Metadata preservation
- Multiple export formats:
- CSV
- JSON
- Parquet
- DuckDB
- SQLite
- Optional central output directory
- Optional progress/logging controls

📄 Example config.yaml
# ============================
# Combiner Configuration File
# ============================

data_dir: "./Data"

output_formats:
  - parquet
  - duckdb
  - csv

validation:
  enabled: true
  require_schema: true
  drop_invalid_rows: true

schema:
  timestamp: datetime
  open: float
  high: float
  low: float
  close: float
  volume: int

metadata:
  enabled: true

logging:
  level: "INFO"
  to_file: false

tickers: "all"

export:
  save_in_ticker_dir: true
  output_dir: "./Combined"

progress:
  enabled: true



▶️ Running the Combiner
python combiner.py


The combiner will:
- Load config.yaml
- Identify tickers
- Load all CSV/JSON files
- Validate and enforce schema
- Combine and sort data
- Drop duplicates
- Export to selected formats
- Save metadata
Example output:
SPY_combined.parquet
SPY_combined.csv
SPY_combined_metadata.json



📦 Example Combined Output (Parquet)
The combined dataset contains:
timestamp (datetime)
open      (float)
high      (float)
low       (float)
close     (float)
volume    (int)


Sorted chronologically and deduplicated.


🧠 How It Works
This project is built as a two‑stage market‑data pipeline, designed to be modular, fault‑tolerant, and easy to extend.
1. Downloader Stage — Raw Data Ingestion
The downloader retrieves 1‑minute intraday candles from Alpha Vantage’s premium month‑based API.
It works month‑by‑month to ensure:
- Maximum reliability
- Resume‑safe operation
- Minimal wasted API calls
- Clean, predictable file structure
Each month is saved as a standalone JSON file inside a ticker‑specific directory.
This structure makes the ingestion layer robust and easy to debug — if a single month fails or becomes corrupted, you can delete just that file and re‑run the downloader.

2. Combiner Stage — Validation, Normalization, and Export
The Polars‑based combiner reads the raw monthly files and performs:
- Schema enforcement
- Type casting
- Timestamp parsing
- Row‑level validation
- Sorting and deduplication
- Metadata generation
- Multi‑format export

All behavior is controlled by a single config.yaml file, which defines:
- Input directory
- Output formats
- Schema
- Validation rules
- Logging level
- Ticker selection
- Output directory behavior

This separation of concerns keeps the pipeline clean:
- The downloader focuses on acquisition
- The combiner focuses on data quality and structure
Together, they form a complete ingestion + normalization workflow suitable for quantitative research.

🧩 Design Decisions
This project was an assignment that I just kept adding to, to make it more useful for my own needs to build sufficient historical data 
    from which I can reprocess and run back testing analysis or to train ML models without having to redownload on an ongoing basis.
1. Month‑Based Downloading
Alpha Vantage’s premium API allows month‑granular requests.
Downloading one month at a time:
- Reduces API failures
- Makes the process resume‑safe
- Keeps files small and manageable
- Avoids re‑downloading large datasets
This is a common pattern in production ingestion pipelines.

2. Directory‑Per‑Ticker Structure
Storing each ticker in its own folder:
- Keeps the dataset organized
- Makes debugging easier
- Allows partial re‑runs
- Supports parallelization in future versions
This mirrors how many financial data vendors structure their raw data.

3. Polars Instead of Pandas
Polars is chosen for the combiner because it is:
- Faster
- More memory‑efficient
- Strongly typed
- Built on Apache Arrow
- Designed for analytical workloads
This makes it ideal for large intraday datasets.

4. Config‑Driven Architecture
Using a config.yaml file:
- Removes hardcoded values
- Makes the tool reproducible
- Allows multiple configurations (dev, prod, premium)
- Keeps the code clean and declarative
- Mirrors real ETL frameworks like Airflow, Dagster, and Prefect
This is the kind of design decision that hiring managers notice.

5. Multi‑Format Export
Supporting CSV, JSON, Parquet, DuckDB, and SQLite ensures:
- Compatibility with many tools
- Efficient storage (Parquet)
- Fast analytics (DuckDB)
- Easy inspection (CSV/JSON)
This flexibility demonstrates awareness of modern data workflows.

🦾 Why Polars + DuckDB?
Polars and DuckDB have become the modern “power duo” for local analytics and data engineering.
Polars
Polars is a Rust‑based DataFrame library that is:
- Columnar
- Vectorized
- Lazy‑execution capable
- Arrow‑native
- Extremely fast
It outperforms pandas on:
- Large datasets
- Group‑bys
- Joins
- Type‑safe operations
- Memory efficiency

For intraday OHLCV data — which can easily reach tens of millions of rows — Polars is a perfect fit.

DuckDB
DuckDB is often described as:
“SQLite for analytics.”

It is:
- Columnar
- In‑process
- Zero‑configuration
- Blazing fast for analytical queries
- Arrow‑native
- Polars‑compatible
- Parquet‑native

DuckDB excels at:
- Time‑series queries
- Aggregations
- Window functions
- Joins across large datasets
- Ad‑hoc analysis

For quant research, DuckDB is dramatically faster and more ergonomic than SQLite.

Why They Work So Well Together
Polars and DuckDB both speak Apache Arrow, which means:
- Zero‑copy data interchange
- No serialization overhead
- Instant conversion between DataFrame ↔ SQL engine
- Seamless integration
This makes your pipeline modern, efficient, and aligned with current industry trends.


---------------------------------------------
🛠 Future Enhancements
---------------------------------------------
This repository is designed to evolve into a full market‑data pipeline.
Planned modules include:
- Aggregator (5m, 15m, 1h, daily candles)
- Indicator engine (RSI, EMA, VWAP, MACD, etc.)
- Database loaders (Postgres, ClickHouse)
- CLI wrapper for the combiner
- Scheduler for automated monthly updates

📄 License
MIT License — free to use, modify, and extend.

🤝 Contributions
Contributions, feature requests, and pull requests are welcome.
This project is intentionally modular to encourage extension and experimentation.


