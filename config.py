"""
Enterprise Text-to-SQL & Analytics BI Bot - Configuration Module
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

# Base Directories
BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# Database Configuration (PostgreSQL)
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "945234")

# SQLAlchemy Connection URL
DATABASE_URL = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# LLM Specification & Offline Engine Settings
MODEL_NAME = "Qwen2.5-Coder-7B-Instruct"
QUANTIZATION = "Q4_K_M"
DEFAULT_MODEL_FILENAME = "qwen2.5-coder-7b-instruct-q4_k_m.gguf"

# Model file path - check environment variable first, then models/ directory
DEFAULT_MODEL_PATH = str(MODELS_DIR / DEFAULT_MODEL_FILENAME)
MODEL_PATH = os.getenv("MODEL_PATH", DEFAULT_MODEL_PATH)

# llama.cpp Runtime Parameters (Optimized for local CPU & low latency)
N_CTX = int(os.getenv("N_CTX", "1024"))
N_GPU_LAYERS = int(os.getenv("N_GPU_LAYERS", "-1"))  # -1 for GPU if available, 0 for CPU
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "120"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.0"))
N_THREADS = int(os.getenv("N_THREADS", "4"))
N_BATCH = int(os.getenv("N_BATCH", "512"))

# Database Schema & Metadata for Prompt Injection
DB_SCHEMA_PROMPT = """
DATABASE SCHEMA & RELATIONSHIPS:
PostgreSQL Database: postgres

Table 1: store_products (11,050 rows)
- product_id (INTEGER, PRIMARY KEY) -- Unique product identifier
- product_name (VARCHAR) -- Name/title of the product
- category (VARCHAR(50)) -- Product categories: 'Electronics', 'Apparel', 'Home & Kitchen', 'Beauty & Personal Care', 'Books & Stationery', 'Sports & Fitness'
- brand (VARCHAR(50)) -- Product brands: e.g. 'Sony', 'Adidas', 'Samsung', 'Philips', 'Puma', 'Dove', 'Levi''s', 'LG', 'Bose', 'Nivia', etc.
- cost_price (NUMERIC(10,2)) -- Manufacturing / procurement cost
- warranty_months (INTEGER) -- Warranty duration in months

Table 2: store_sales (65,000 rows)
- sale_id (INTEGER, PRIMARY KEY) -- Unique sale transaction ID
- product_id (INTEGER, FOREIGN KEY REFERENCES store_products(product_id)) -- Foreign key linked to store_products
- sale_date (DATE) -- Transaction date (Range: 2000-05-05 to 2020-04-01)
- quantity_sold (INTEGER) -- Number of units sold in transaction
- selling_price (NUMERIC(10,2)) -- Price per unit sold
- total_sales_amount (NUMERIC(12,2)) -- Total revenue for transaction
- profit (NUMERIC(12,2)) -- Profit generated (total_sales_amount - (cost_price * quantity_sold) - discounts)
- discount_applied (NUMERIC(5,2)) -- Discount applied in percentage or value
- payment_method (VARCHAR(50)) -- Methods: 'Debit Card', 'Credit Card', 'Cash', 'Net Banking', 'UPI'
- customer_region (VARCHAR(50)) -- Regions: 'North', 'South', 'Central', 'West', 'East'

RELATIONSHIP / JOIN CONDITION:
store_sales.product_id = store_products.product_id
Use INNER JOIN or LEFT JOIN between store_sales (s) and store_products (p) when questions require both product details (category, brand, product_name) and sales data (profit, total_sales_amount, quantity_sold, sale_date, etc.).
"""

