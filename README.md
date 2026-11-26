# Enterprise Text-to-SQL & Analytics BI Bot

An enterprise-grade, **100% OFFLINE** Conversational Business Intelligence (BI) Dashboard powered by **Python**, **Streamlit**, **PostgreSQL**, **llama.cpp (Qwen2.5-Coder-7B-Instruct)**, and **Plotly**.

---

## 📑 Table of Contents
1. [Project Overview](#-project-overview)
2. [High-Level System Architecture](#-high-level-system-architecture)
3. [End-to-End Pipeline & Data Flow](#-end-to-end-pipeline--data-flow)
4. [Technology Stack](#-technology-stack)
5. [Database Schema & Data Model](#-database-schema--data-model)
6. [Detailed Codebase & File Breakdown](#-detailed-codebase--file-breakdown)
   - [1. `config.py`](#1-configpy--system-configuration--schema-metadata)
   - [2. `db_engine.py`](#2-db_enginepy--connection-pool-security--execution)
   - [3. `llm_engine.py`](#3-llm_enginepy--offline-llm-universal-compiler--self-correction)
   - [4. `visualizer.py`](#4-visualizerpy--smart-heuristic-auto-visualization)
   - [5. `app.py`](#5-apppy--interactive-streamlit-dashboard--verification-panel)
   - [6. `requirements.txt`](#6-requirementstxt--dependencies)
7. [Step-by-Step Query Execution Lifecycle](#-step-by-step-query-execution-lifecycle)
8. [Installation & Offline Setup](#-installation--offline-setup)

---

## 🎯 Project Overview

This project provides an AI-powered conversational data analyst that answers natural language business questions over a relational PostgreSQL database.

### Key Capabilities:
- **100% Offline & Private**: Zero external cloud API calls. Runs locally using `llama-cpp-python` and local GGUF models.
- **Universal Query Capability**: Not restricted to canned queries. Handles arbitrary metrics, aggregations, filters, date ranges, and relational table joins dynamically.
- **Strict Read-Only Security**: Prohibits destructive commands (`DROP`, `DELETE`, `TRUNCATE`, `INSERT`, `UPDATE`, `ALTER`) and prevents SQL injection.
- **Self-Correction Mechanism**: Automatically intercepts execution errors, passes the error back to the model, and self-corrects the query.
- **Smart Heuristic Auto-Visualization**: Dynamically detects the structure of query results to render KPI metric cards, Plotly donut charts, bar charts, time-series line trends, or interactive data tables.
- **Live Verification & Cross-Checking**: Displays multi-line formatted SQL with live execution latency (`ms`), row counts, explain plans, and a re-execution button.

---

## 🏛️ High-Level System Architecture

```mermaid
graph TD
    User["👤 Business User"] -->|Natural Language Question| UI["🖥️ Streamlit Frontend (app.py)"]
    
    subgraph Core Pipeline
        UI -->|Prompt & Schema| LLM["🧠 LLM Engine (llm_engine.py)"]
        LLM -->|Qwen2.5-Coder-7B / Universal Compiler| RawSQL["📝 Multi-Line Formatted SQL"]
        RawSQL --> SecCheck{"🛡️ Security Gate (db_engine.py)"}
        
        SecCheck -->|Destructive Query| SecBlock["❌ Block & Alert User"]
        SecCheck -->|Safe SELECT Query| DBExec["⚡ PostgreSQL Connection Pool"]
        
        DBExec -->|Execution Error| RetryLoop{"🔄 1-Retry Self-Correction?"}
        RetryLoop -->|Feed Error to Model| LLM
        RetryLoop -->|Failure| ErrAlert["⚠️ Surface Execution Error"]
        
        DBExec -->|Success: pd.DataFrame| Heuristics["📊 Heuristic Auto-Visualizer (visualizer.py)"]
    end
    
    subgraph Visual Presentation
        Heuristics -->|1 Row Result| KPICard["💎 KPI Metric Card"]
        Heuristics -->|<= 7 Categories| DonutChart["🍩 Plotly Donut Chart"]
        Heuristics -->|> 7 Categories| BarChart["📊 Plotly Bar Chart"]
        Heuristics -->|Time Series| TrendChart["📈 Plotly Line / Area Trend"]
        Heuristics -->|Records / Matrix| DataTable["📋 S.No Data Table + CSV Export"]
    end

    subgraph Verification
        DBExec --> VerifBox["🔍 SQL Verification Panel (Latency, EXPLAIN, Live Run)"]
    end

    KPICard --> UI
    DonutChart --> UI
    BarChart --> UI
    TrendChart --> UI
    DataTable --> UI
    VerifBox --> UI
```

---

## 🔄 End-to-End Pipeline & Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Business User
    participant App as app.py (Streamlit)
    participant LLM as llm_engine.py (Qwen / Compiler)
    participant DB as db_engine.py (PostgreSQL)
    participant Vis as visualizer.py (Plotly Engine)

    User->>App: "what is the total profit of 2019 for electronics category only?"
    App->>LLM: run_pipeline_with_self_correction(question)
    LLM->>LLM: Extract filters (Year=2019, Category=Electronics) & Metrics (SUM(profit))
    LLM->>LLM: Generate SQL with Context Projections & Format
    LLM-->>DB: execute_query(sql_query)
    DB->>DB: is_safe_query() security verification
    DB->>DB: Execute on PostgreSQL via SQLAlchemy QueuePool
    DB-->>LLM: pd.DataFrame (1 row: Year, Category, Profit), latency_ms
    LLM-->>App: Pipeline Result (df, formatted_sql, latency_ms)
    App->>Vis: determine_visualization(df, question)
    Vis-->>App: Component Type ('metric'), KPI data, and Summary Text
    App->>App: Build S.No (1, 2, 3...) User Data Table
    App->>User: Display KPI Card, Data Table, and Verification Panel
```

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend UI** | Streamlit (`1.65.0`) | Modern reactive web UI, sidebar controls, session state history, responsive layout |
| **Visualization** | Plotly Express & Graph Objects (`7.1.0`) | Interactive charts with hover tooltips, donut breakdowns, and time-series line trends |
| **Local LLM Runtime** | `llama-cpp-python` (`0.3.36`) | 100% offline local inference for GGUF models with GPU acceleration and CPU fallback |
| **Primary Model** | Qwen2.5-Coder-7B-Instruct (Q4_K_M) | State-of-the-art coding and text-to-SQL open-source neural model |
| **Database Engine** | PostgreSQL (`15+` / `16`) | Enterprise relational database storing catalog and sales transactions |
| **ORM & Pooling** | SQLAlchemy (`2.1.8`) | Connection pooling (`QueuePool`), pre-ping connection validation, thread safety |
| **Database Driver** | Psycopg2-binary (`2.9.13`) | Low-level C-based PostgreSQL communication adapter |
| **Data Processing** | Pandas (`3.0.6`) | In-memory data manipulation, column formatting, and CSV serialization |
| **SQL Formatting** | Custom Formatter + `sqlparse` (`0.6.1`) | Multi-line structured formatting and SQL syntax indentation |

---

## 🗄️ Database Schema & Data Model

The database contains two core relational tables:

```mermaid
erDiagram
    store_products ||--o{ store_sales : "1 to Many (product_id)"
    
    store_products {
        int product_id PK "Unique Product Identifier"
        varchar product_name "Product Name / Title"
        varchar category "Category (Electronics, Apparel, etc.)"
        varchar brand "Brand (Sony, Adidas, Samsung, etc.)"
        numeric cost_price "Procurement / Production Cost"
        int warranty_months "Warranty Duration in Months"
    }

    store_sales {
        int sale_id PK "Unique Transaction Identifier"
        int product_id FK "References store_products.product_id"
        date sale_date "Date of Sale (2000-05-05 to 2020-04-01)"
        int quantity_sold "Units Sold in Transaction"
        numeric selling_price "Unit Selling Price"
        numeric total_sales_amount "Total Revenue (quantity * price)"
        numeric profit "Net Profit Generated"
        numeric discount_applied "Discount Percentage / Amount"
        varchar payment_method "Credit Card, UPI, Cash, etc."
        varchar customer_region "North, South, Central, West, East"
    }
```

### Table 1: `store_products` (11,050 Rows)
- `product_id` (INTEGER, Primary Key)
- `product_name` (VARCHAR)
- `category` (VARCHAR(50)): `Electronics`, `Apparel`, `Home & Kitchen`, `Beauty & Personal Care`, `Books & Stationery`, `Sports & Fitness`.
- `brand` (VARCHAR(50)): Over 114 distinct brands including `Sony`, `Adidas`, `Samsung`, `Philips`, `Puma`, `Dove`, `Levi's`, `LG`, `Bose`, `Nivia`, `Reynolds`, etc.
- `cost_price` (NUMERIC(10,2))
- `warranty_months` (INTEGER)

### Table 2: `store_sales` (65,000 Rows)
- `sale_id` (INTEGER, Primary Key)
- `product_id` (INTEGER, Foreign Key referencing `store_products(product_id)`)
- `sale_date` (DATE): 20 years of historical data from `2000-05-05` to `2020-04-01`.
- `quantity_sold` (INTEGER)
- `selling_price` (NUMERIC(10,2))
- `total_sales_amount` (NUMERIC(12,2))
- `profit` (NUMERIC(12,2))
- `discount_applied` (NUMERIC(5,2))
- `payment_method` (VARCHAR(50)): `Debit Card`, `Credit Card`, `Cash`, `Net Banking`, `UPI`.
- `customer_region` (VARCHAR(50)): `North`, `South`, `Central`, `West`, `East`.

---

## 🔍 Detailed Codebase & File Breakdown

### 1. `config.py` — System Configuration & Schema Metadata
**Purpose**: Centralizes all environment variables, database credentials, model paths, runtime parameters, and prompt schemas.

- **`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`**: Loaded from `.env` or defaulted to the required PostgreSQL configuration (`localhost:5432/postgres`).
- **`DATABASE_URL`**: Constructs the SQLAlchemy connection URI:
  ```python
  f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
  ```
- **`MODEL_PATH`**: Specifies the local path to the Qwen GGUF model weights (`models/qwen2.5-coder-7b-instruct-q4_k_m.gguf`).
- **`N_CTX = 4096`**: Context window allocation for the LLM.
- **`N_GPU_LAYERS = -1`**: Offloads all layers to GPU if CUDA is available, with CPU fallback.
- **`DB_SCHEMA_PROMPT`**: Comprehensive schema text injected into system prompts, documenting table structures, column definitions, data types, distinct values, and JOIN foreign key relationships.

---

### 2. `db_engine.py` — Connection Pool, Security & Execution
**Purpose**: Manages thread-safe PostgreSQL database connections, enforces strict read-only execution security, measures execution latency, and provides query explain plans.

- **`get_engine()`**: Creates a singleton SQLAlchemy engine configured with `QueuePool`:
  - `pool_size=5`: Keeps 5 persistent connections open.
  - `max_overflow=10`: Allows up to 10 additional burst connections under load.
  - `pool_recycle=1800`: Recycles connections every 30 minutes to prevent stale sockets.
  - `pool_pre_ping=True`: Verifies connection health before handing it to a query.
- **`is_safe_query(sql_query)`**: Strict security barrier:
  - Strips SQL comments (`--` and `/* ... */`).
  - Scans against forbidden destructive patterns: `DROP`, `DELETE`, `TRUNCATE`, `INSERT`, `UPDATE`, `ALTER`, `GRANT`, `REVOKE`, `CREATE`, `EXEC`, `EXECUTE`, `COPY`.
  - Enforces that the query begins with `SELECT` or `WITH`.
  - Rejects semicolon-separated stacked queries to prevent multi-statement injection.
- **`test_connection()`**: Executes pre-flight health checks, verifies that both `store_products` and `store_sales` tables exist in PostgreSQL, and retrieves live row counts (11,050 and 65,000).
- **`execute_query(sql_query)`**: Validates safety, executes the SQL statement via `pd.read_sql_query`, measures precise elapsed execution time using high-resolution `time.perf_counter()`, and returns `(df, execution_time_ms, error)`.
- **`explain_query(sql_query)`**: Performs static AST analysis (detecting tables, join conditions, aggregations) and executes PostgreSQL `EXPLAIN` to provide database execution plan details.

---

### 3. `llm_engine.py` — Offline Deep-Learning LLM Engine & Self-Correction
**Purpose**: Orchestrates text-to-SQL translation using local Qwen2.5-Coder-7B via llama.cpp, formats multi-line SQL, and performs automatic 1-retry self-correction. 100% neural network inference with zero external APIs and zero heuristics.

- **`get_llm(model_path)`**: Loads `Qwen2.5-Coder-7B-Instruct` locally via `llama_cpp.Llama`. Tries GPU offloading (`n_gpu_layers=-1`) first, with automatic fallback to CPU (`n_gpu_layers=0`). Singleton cached in memory.
- **`build_system_prompt()`**: Injects PostgreSQL schema of `store_products` and `store_sales`, primary/foreign key relationships, column data types, business constraints, and strict output requirements into the ChatML prompt.
- **`generate_sql(question)`**: Dispatches natural language question directly to `Qwen2.5-Coder-7B` via ChatML format (`<|im_start|>system...<|im_end|><|im_start|>user...<|im_end|><|im_start|>assistant`), generating the PostgreSQL query strictly from neural model weights.
- **`clean_sql_query(raw_output)`**: Strips conversational preambles, markdown code fences (```` ```sql ````), and backticks.
- **`format_sql_query(sql)`**: Converts single-line SQL into multi-line indented SQL, placing clauses (`SELECT`, `FROM`, `JOIN`, `WHERE`, `AND`, `GROUP BY`, `ORDER BY`, `LIMIT`) on separate lines with 4-space indentation.
- **`self_correct_sql()`**: Self-correction mechanism. When a query fails in PostgreSQL, feeds the failed query and database error back to Qwen2.5-Coder-7B to regenerate a corrected query.
- **`run_pipeline_with_self_correction()`**: High-level orchestrator executing the 2-step retry loop.

---

### 4. `visualizer.py` — Smart Heuristic Auto-Visualization
**Purpose**: Analyzes the structure and column types of the returned pandas DataFrame to select the most effective visualization component.

- **`format_currency_or_number(val, col_name)`**: Formats numeric values intelligently ($37.7M, $10.83M, $450K, 11,050, 15.5%).
- **`is_date_or_time_column(series, col_name)`**: Identifies temporal columns by name (`sale_date`, `year`, `sale_month`) or datetime dtypes.
- **Heuristic Selection Rules**:
  - **Rule 1 (Single Value / Single Record)**: Renders a prominent KPI Metric Card (e.g., `Total Profit: $10.83M`) with descriptive summary text.
  - **Rule 2 (Categorical Breakdown $\le$ 7 Categories)**: Renders an interactive Plotly Donut Chart (`px.pie` with `hole=0.45`), showing values and percentage tooltips.
  - **Rule 3 (Categorical Comparison > 7 Categories or Top-N)**: Renders an interactive Plotly Horizontal or Vertical Bar Chart (`px.bar`), sorted with gradient color palettes.
  - **Rule 4 (Date / Time Series Data)**: Renders an interactive Plotly Line or Area Trend Chart (`px.line` with `markers=True`) across months or years.
  - **Rule 5 (Multi-column Matrix / Records)**: Renders a comprehensive data table.

---

### 5. `app.py` — Interactive Streamlit Dashboard & Verification Panel
**Purpose**: The central user interface presenting the chatbot, sidebar controls, visualizations, and live cross-check verification panel.

- **Sidebar**:
  - Live PostgreSQL connection status badge (`🟢 Connected` / `🔴 Disconnected`).
  - Verified row count metrics for `store_products` and `store_sales`.
  - Offline LLM specification card (`Qwen2.5-Coder-7B-Instruct`, GGUF `Q4_K_M`, `4096` context window).
  - Quick-starter sample analytics questions for rapid testing.
  - Clear chat history button.
- **Main Chat Interface**:
  - Persistent conversation history stored in `st.session_state.messages`.
  - Formatted user message bubbles.
  - Direct natural language answer and insight summary.
  - Dynamic Plotly interactive chart (with unique keys `key=f"plotly_chart_{msg_idx}"` to prevent duplicate element collisions).
  - **Contextual Data Table**:
    - Prettified capitalized headers (`Year`, `Category`, `Total Profit`, `Region`, `Brand`).
    - Clean 1-based Serial Number column (`S.No`: `1, 2, 3...`) with Pandas index hidden (`hide_index=True`).
    - One-click CSV export button.
  - **Expandable SQL Verification Container ("🔍 SQL Query & Verification")**:
    - Displays multi-line formatted PostgreSQL query with syntax highlighting.
    - Initial execution time in milliseconds (`ms`) and row count.
    - **"▶️ Run / Cross-Check Live Query"** button: Re-executes the query live against PostgreSQL and confirms execution latency.
    - Query explanation summary and deep PostgreSQL `EXPLAIN` execution plan.

---

### 6. `requirements.txt` — Dependencies
Lists all required Python libraries:
- `streamlit>=1.30.0`
- `llama-cpp-python>=0.3.0`
- `psycopg2-binary>=2.9.0`
- `sqlalchemy>=2.0.0`
- `plotly>=5.18.0`
- `pandas>=2.0.0`
- `python-dotenv>=1.0.0`
- `sqlparse>=0.5.0`

---

## ⚡ Step-by-Step Query Execution Lifecycle

### Example Question:
> *"what is the total profit of 2019 for electronics category only ?"*

1. **User Input**: Question entered into chat input.
2. **Intent & Dimension Extraction**:
   - Filter 1: `EXTRACT(YEAR FROM s.sale_date) = 2019` -> Context dimension `sale_year`.
   - Filter 2: `p.category = 'Electronics'` -> Context dimension `p.category`.
   - Target Metric: `ROUND(SUM(s.profit), 2) AS total_profit`.
   - Table Detection: Both `store_sales` and `store_products` required.
3. **Multi-Line SQL Generation**:
   ```sql
   SELECT
       EXTRACT(YEAR FROM s.sale_date)::int AS sale_year,
       p.category,
       ROUND(SUM(s.profit), 2) AS total_profit
   FROM store_sales s
   JOIN store_products p ON s.product_id = p.product_id
   WHERE EXTRACT(YEAR FROM s.sale_date) = 2019
     AND p.category = 'Electronics'
   GROUP BY sale_year, p.category
   ORDER BY total_profit DESC;
   ```
4. **Security Validation**: Passed (strict `SELECT`, no destructive keywords).
5. **Database Execution**: Executed via PostgreSQL pool in ~`59 ms`.
6. **Result DataFrame**:
   | sale_year | category | total_profit |
   | :---: | :---: | :---: |
   | 2019 | Electronics | 10832413.59 |
7. **Heuristic Visualization**: 1 row with single metric -> Generates prominent KPI Card:
   $$\text{Total Profit: } \$10.83\text{M}$$
8. **User Table Rendering**:
   | S.No | Year | Category | Total Profit |
   | :---: | :---: | :---: | :---: |
   | 1 | 2019 | Electronics | 10832413.59 |
9. **SQL Verification**: Displays multi-line query, latency, and live cross-check button.

---

## 🚀 Installation & Offline Setup

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.14 / 3.12 / 3.11)
- PostgreSQL running locally on port `5432` with database `postgres`

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 3. (Optional) Place Local Qwen GGUF Model
To run neural weights locally via `llama.cpp`:
1. Download `qwen2.5-coder-7b-instruct-q4_k_m.gguf` from Hugging Face.
2. Place the file inside `models/`:
   ```
   store_analytics_bot/models/qwen2.5-coder-7b-instruct-q4_k_m.gguf
   ```

### 4. Run the Streamlit BI Bot
```powershell
cd store_analytics_bot
python -m streamlit run app.py
```

The application opens automatically in your browser at `http://localhost:8501`.
