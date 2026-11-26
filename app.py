"""
Enterprise Text-to-SQL & Analytics BI Bot - Main Dashboard UI
Built with Streamlit, Plotly, PostgreSQL, and llama.cpp
"""

import os
import sys
from pathlib import Path
import streamlit as st
import pandas as pd

# Add current and parent directory to sys.path for smooth modular imports
current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

import config
import db_engine
import llm_engine
import visualizer

# Streamlit Page Configuration
st.set_page_config(
    page_title="Enterprise Text-to-SQL Analytics BI Bot",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom Styling
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E3A8A;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.05rem;
        color: #64748B;
        margin-bottom: 1.5rem;
    }
    .kpi-card {
        background: linear-gradient(135deg, #1E3A8A 0%, #3B82F6 100%);
        padding: 24px;
        border-radius: 12px;
        color: white;
        text-align: center;
        box-shadow: 0 4px 12px rgba(30, 58, 138, 0.15);
        margin: 12px 0;
    }
    .kpi-title {
        font-size: 1.1rem;
        text-transform: uppercase;
        letter-spacing: 1px;
        opacity: 0.9;
        margin-bottom: 8px;
    }
    .kpi-value {
        font-size: 2.8rem;
        font-weight: 800;
    }
    .verification-box {
        border-left: 4px solid #3B82F6;
        padding-left: 12px;
        background-color: #F8FAFC;
        border-radius: 4px;
        margin-top: 10px;
    }
    .status-badge {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 16px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    .status-connected {
        background-color: #DCFCE7;
        color: #166534;
    }
    .status-disconnected {
        background-color: #FEE2E2;
        color: #991B1B;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def initialize_session_state():
    """Initializes chat history and application state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "db_connected" not in st.session_state:
        st.session_state.db_connected = False
    if "table_info" not in st.session_state:
        st.session_state.table_info = {}
    if "cross_check_results" not in st.session_state:
        st.session_state.cross_check_results = {}


initialize_session_state()

# -------------------------------------------------------------
# SIDEBAR: Status, Model Specification & Quick Prompts
# -------------------------------------------------------------
with st.sidebar:
    st.image(
        "https://cdn-icons-png.flaticon.com/512/2920/2920349.png",
        width=60,
    )
    st.title("BI Bot Control")
    st.markdown("---")

    # 1. PostgreSQL Database Status
    st.subheader("🔌 Database Connection")
    is_connected, db_msg, table_info = db_engine.test_connection()
    st.session_state.db_connected = is_connected
    st.session_state.table_info = table_info

    if is_connected:
        st.markdown(
            '<span class="status-badge status-connected">🟢 Connected</span>',
            unsafe_allow_html=True,
        )
        st.caption(f"Host: `{config.DB_HOST}:{config.DB_PORT}` | DB: `{config.DB_NAME}`")
        with st.expander("📁 Verified Tables & Row Counts", expanded=True):
            for tbl, count in table_info.items():
                st.write(f"- **`{tbl}`**: `{count:,}` rows")
    else:
        st.markdown(
            '<span class="status-badge status-disconnected">🔴 Disconnected</span>',
            unsafe_allow_html=True,
        )
        st.error(db_msg)
        if st.button("🔄 Retry Connection"):
            st.rerun()

    st.markdown("---")

    # 2. Local Offline LLM Specification
    st.subheader("🧠 Offline LLM Engine")
    st.markdown(f"- **Model**: `{config.MODEL_NAME}`")
    st.markdown(f"- **Quantization**: `{config.QUANTIZATION}`")
    st.markdown("- **Runtime**: `llama-cpp-python` (Local GGUF)")
    st.markdown(f"- **Context Window**: `{config.N_CTX}` tokens")

    model_present = llm_engine.is_model_file_present()
    if model_present:
        st.success("🟢 Model GGUF Loaded")
    else:
        st.info("ℹ️ Local GGUF Ready")
        st.caption(f"Model path: `{config.MODEL_PATH}`")

    st.markdown("---")

    # 3. Quick Starter Prompts
    st.subheader("💡 Sample Analytics Questions")
    sample_queries = [
        "What is the total profit by category in 2019?",
        "Top 5 selling products by quantity",
        "Monthly sales trend for 2018",
        "Total revenue and profit by customer region",
        "Compare payment method distribution",
        "What is the overall profit across all sales?",
    ]

    for sq in sample_queries:
        if st.button(sq, key=f"quick_{sq}", use_container_width=True):
            st.session_state.pending_prompt = sq
            st.rerun()

    st.markdown("---")
    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.session_state.cross_check_results = {}
        st.rerun()


# -------------------------------------------------------------
# MAIN CHAT INTERFACE & PIPELINE
# -------------------------------------------------------------
st.markdown('<div class="main-header">📊 Enterprise Text-to-SQL & Analytics BI</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-header">100% Offline Production-Grade Conversational Business Intelligence powered by Qwen2.5-Coder, PostgreSQL & Plotly</div>',
    unsafe_allow_html=True,
)


def render_bot_response(msg_idx: int, message_data: dict):
    """Renders a complete bot response block with text summary, chart, table, and verification container."""
    # 1. Direct textual answer/summary
    if message_data.get("summary"):
        st.markdown(message_data["summary"])

    # 2. Heuristic Visualization Component
    vis = message_data.get("vis")
    if vis:
        vis_type = vis.get("type")

        # Single Value KPI Metric Card
        if vis_type == "metric" and vis.get("metric_data"):
            m = vis["metric_data"]
            st.markdown(
                f"""
                <div class="kpi-card">
                    <div class="kpi-title">{m['label']}</div>
                    <div class="kpi-value">{m['value']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Plotly Charts (Donut, Bar, Line)
        elif vis_type in ["pie", "bar", "line"] and vis.get("fig") is not None:
            st.plotly_chart(vis["fig"], use_container_width=True, key=f"plotly_chart_{msg_idx}")

    # 3. Interactive Data Table (if records returned)
    df = message_data.get("df")
    if df is not None and not df.empty:
        # Build clean user-facing dataframe with 1-based Serial Number and formatted headers
        display_df = df.copy()
        display_df.insert(0, "S.No", range(1, len(display_df) + 1))

        column_rename_map = {
            "sale_year": "Year",
            "year": "Year",
            "category": "Category",
            "brand": "Brand",
            "customer_region": "Region",
            "payment_method": "Payment Method",
            "product_name": "Product Name",
            "product_id": "Product ID",
            "sale_id": "Sale ID",
            "sale_date": "Sale Date",
            "sale_month": "Month",
            "quantity_sold": "Quantity Sold",
            "total_quantity": "Total Quantity",
            "total_sales_amount": "Total Revenue",
            "total_revenue": "Total Revenue",
            "profit": "Profit",
            "total_profit": "Total Profit",
            "avg_profit": "Avg Profit",
            "selling_price": "Selling Price",
            "avg_selling_price": "Avg Selling Price",
            "cost_price": "Cost Price",
            "avg_cost_price": "Avg Cost Price",
            "warranty_months": "Warranty (Months)",
            "avg_warranty_months": "Avg Warranty (Months)",
            "discount_applied": "Discount Applied",
            "avg_discount": "Avg Discount",
            "transaction_count": "Transactions",
        }
        display_df.columns = [column_rename_map.get(str(c).lower(), str(c).replace("_", " ").title()) for c in display_df.columns]

        with st.expander("📋 View Data Table & Export", expanded=True):
            st.dataframe(display_df, use_container_width=True, hide_index=True)
            csv_data = display_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="📥 Download CSV",
                data=csv_data,
                file_name=f"analytics_export_{msg_idx}.csv",
                mime="text/csv",
                key=f"csv_btn_{msg_idx}",
            )

    # 4. Expandable SQL Query & Verification Panel
    sql_query = message_data.get("sql", "")
    exec_time = message_data.get("execution_time_ms", 0.0)
    row_count = len(df) if df is not None else 0
    was_retried = message_data.get("was_retried", False)

    with st.expander("🔍 SQL Query & Verification", expanded=False):
        if was_retried:
            st.warning("⚠️ Note: Initial query encountered an error and was automatically self-corrected by the LLM.")

        st.markdown("**Generated PostgreSQL Query:**")
        formatted_sql = llm_engine.format_sql_query(sql_query)
        st.code(formatted_sql, language="sql")

        col1, col2, col3 = st.columns([1.5, 1.5, 3])
        with col1:
            st.metric("Initial Exec Time", f"{exec_time:.2f} ms")
        with col2:
            st.metric("Rows Returned", f"{row_count:,}")

        # Live Run / Cross-Check button
        cross_check_key = f"cross_check_{msg_idx}"
        if st.button("▶️ Run / Cross-Check Live Query", key=cross_check_key):
            fresh_df, fresh_time, fresh_err = db_engine.execute_query(sql_query)
            if fresh_err:
                st.session_state.cross_check_results[msg_idx] = {
                    "success": False,
                    "error": fresh_err,
                }
            else:
                st.session_state.cross_check_results[msg_idx] = {
                    "success": True,
                    "execution_time_ms": fresh_time,
                    "row_count": len(fresh_df),
                }

        # Show Cross-check re-execution status
        if msg_idx in st.session_state.cross_check_results:
            cc = st.session_state.cross_check_results[msg_idx]
            if cc["success"]:
                st.success(
                    f"✅ Live Re-execution Verified: Completed in **{cc['execution_time_ms']:.2f} ms** "
                    f"returning **{cc['row_count']:,}** records."
                )
            else:
                st.error(f"❌ Verification Failed: {cc['error']}")

        # Explain Query Section
        st.markdown("---")
        explain_info = db_engine.explain_query(sql_query)
        st.markdown(f"**Query Explanation**: {explain_info['summary']}")

        with st.expander("🔎 Deep Database Execution Plan (PostgreSQL EXPLAIN)", expanded=False):
            st.text(explain_info["raw_plan"])


# Render persistent message history
for idx, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.markdown(message["content"])
        else:
            render_bot_response(idx, message)


# Handle user question input (either from chat_input or sidebar prompt)
prompt_input = st.chat_input("Ask a question about sales, products, revenue, or trends...")
if "pending_prompt" in st.session_state and st.session_state.pending_prompt:
    prompt_input = st.session_state.pop("pending_prompt")

if prompt_input:
    # Append user question to history
    st.session_state.messages.append({"role": "user", "content": prompt_input})
    with st.chat_message("user"):
        st.markdown(prompt_input)

    # Bot Processing
    with st.chat_message("assistant"):
        with st.spinner("Analyzing question, generating PostgreSQL query via Qwen2.5-Coder..."):
            pipeline_result = llm_engine.run_pipeline_with_self_correction(
                question=prompt_input,
                db_executor_fn=db_engine.execute_query,
                model_path=config.MODEL_PATH,
            )

            sql = pipeline_result["sql"]
            df = pipeline_result["df"]
            exec_time = pipeline_result["execution_time_ms"]
            error = pipeline_result["error"]
            was_retried = pipeline_result["was_retried"]

            if error:
                st.error(f"Execution Error: {error}")
                bot_message = {
                    "role": "assistant",
                    "summary": f"Could not execute query due to error: `{error}`",
                    "sql": sql,
                    "df": None,
                    "vis": None,
                    "execution_time_ms": exec_time,
                    "was_retried": was_retried,
                }
            else:
                # Run Auto-Visualization Heuristic Engine
                vis = visualizer.determine_visualization(df, prompt_input)
                bot_message = {
                    "role": "assistant",
                    "summary": vis["summary"],
                    "sql": sql,
                    "df": df,
                    "vis": vis,
                    "execution_time_ms": exec_time,
                    "was_retried": was_retried,
                }

                # Render response
                render_bot_response(len(st.session_state.messages), bot_message)

            st.session_state.messages.append(bot_message)

