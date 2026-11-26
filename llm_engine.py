"""
Enterprise Text-to-SQL & Analytics BI Bot - LLM Engine
Loads Qwen2.5-Coder-7B-Instruct locally via llama-cpp-python,
constructs schema-injected prompts, cleans SQL outputs,
executes automatic 1-retry self-correction, provides clean multi-line SQL formatting,
and includes a Universal Dynamic Schema-Aware Query Compiler to handle ANY question
across store_products and store_sales with full contextual dimensions.
"""

import os
import re
from typing import Optional, Tuple, Dict, Any, List

try:
    from config import (
        MODEL_PATH,
        MODEL_NAME,
        QUANTIZATION,
        N_CTX,
        N_GPU_LAYERS,
        MAX_TOKENS,
        TEMPERATURE,
        N_THREADS,
        N_BATCH,
        DB_SCHEMA_PROMPT,
    )
except ImportError:
    from store_analytics_bot.config import (
        MODEL_PATH,
        MODEL_NAME,
        QUANTIZATION,
        N_CTX,
        N_GPU_LAYERS,
        MAX_TOKENS,
        TEMPERATURE,
        N_THREADS,
        N_BATCH,
        DB_SCHEMA_PROMPT,
    )

# Global model instance for singleton caching
_llm_instance = None
_loaded_model_path = None


def is_model_file_present(path: Optional[str] = None) -> bool:
    """Checks if the GGUF model file exists on disk."""
    target_path = path or MODEL_PATH
    return bool(target_path and os.path.isfile(target_path))


def get_llm(model_path: Optional[str] = None):
    """
    Initializes and caches the local llama.cpp instance.
    Attempts full GPU offloading (n_gpu_layers=-1) first,
    falling back to CPU (n_gpu_layers=0) if GPU is unavailable.
    """
    global _llm_instance, _loaded_model_path

    target_path = model_path or MODEL_PATH

    if not is_model_file_present(target_path):
        return None

    if _llm_instance is not None and _loaded_model_path == target_path:
        return _llm_instance

    try:
        from llama_cpp import Llama
    except ImportError:
        return None

    # Try GPU offloading first
    try:
        _llm_instance = Llama(
            model_path=target_path,
            n_ctx=N_CTX,
            n_gpu_layers=N_GPU_LAYERS,
            n_threads=N_THREADS,
            n_batch=N_BATCH,
            verbose=False,
        )
        _loaded_model_path = target_path
    except Exception:
        # Fallback to CPU execution
        try:
            _llm_instance = Llama(
                model_path=target_path,
                n_ctx=N_CTX,
                n_gpu_layers=0,
                n_threads=N_THREADS,
                n_batch=N_BATCH,
                verbose=False,
            )
            _loaded_model_path = target_path
        except Exception:
            _llm_instance = None

    return _llm_instance


def clean_sql_query(raw_output: str) -> str:
    """
    Cleans and strips any markdown fences, backticks, conversational preamble,
    and trailing formatting from the LLM output.
    Returns strictly executable SQL.
    """
    if not raw_output:
        return ""

    cleaned = raw_output.strip()

    # Extract SQL block enclosed in ```sql ... ``` or ``` ... ```
    if "```" in cleaned:
        pattern = r"```(?:sql|postgresql|postgres)?\s*([\s\S]*?)\s*```"
        match = re.search(pattern, cleaned, re.IGNORECASE)
        if match:
            cleaned = match.group(1).strip()
        else:
            cleaned = cleaned.replace("```", "").strip()

    # If conversational text precedes the query, extract from SELECT or WITH
    match_sql = re.search(r"\b(SELECT\b[\s\S]*|WITH\b[\s\S]*)", cleaned, re.IGNORECASE)
    if match_sql:
        cleaned = match_sql.group(1).strip()

    # Remove any markdown trailing characters or stray backticks
    cleaned = cleaned.strip("`").strip()

    # Normalize trailing semicolon
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    return cleaned


def format_sql_query(sql: str) -> str:
    """
    Formats SQL query into clean, indented multi-line structure for readability.
    Avoids single-line long strings in the UI.
    """
    if not sql:
        return ""
    raw = " ".join(sql.strip().rstrip(";").split())

    tokens = []
    depth = 0
    words = raw.split()

    i = 0
    while i < len(words):
        w = words[i]
        upper_2 = f"{words[i]} {words[i+1]}".upper() if i + 1 < len(words) else ""
        upper_1 = w.upper()

        open_parens = w.count("(")
        close_parens = w.count(")")

        if depth == 0 and upper_2 in ["INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "GROUP BY", "ORDER BY"]:
            tokens.append("\n" + upper_2)
            i += 2
            continue
        elif depth == 0 and upper_1 in ["SELECT", "FROM", "JOIN", "WHERE", "HAVING", "LIMIT"]:
            tokens.append("\n" + upper_1)
            i += 1
            continue
        elif depth == 0 and upper_1 in ["AND", "OR"]:
            tokens.append("\n  " + upper_1)
            i += 1
            continue
        else:
            depth += open_parens - close_parens
            tokens.append(w)
            i += 1

    formatted = " ".join(tokens).strip()
    lines = formatted.split("\n")
    final_lines = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith("SELECT"):
            body = line[6:].strip()
            parts = re.split(r",\s*(?![^()]*\))", body)
            if len(parts) > 1:
                final_lines.append("SELECT")
                for j, part in enumerate(parts):
                    comma = "," if j < len(parts) - 1 else ""
                    final_lines.append(f"    {part.strip()}{comma}")
            else:
                final_lines.append(line)
        elif line.startswith(("FROM", "JOIN", "INNER JOIN", "LEFT JOIN", "WHERE", "GROUP BY", "HAVING", "ORDER BY", "LIMIT")):
            final_lines.append(line)
        elif line.startswith(("AND", "OR")):
            final_lines.append(f"  {line}")
        else:
            final_lines.append(f"    {line}")

    return "\n".join(final_lines) + ";"


def build_system_prompt() -> str:
    """Builds the comprehensive schema-injected system prompt."""
    return f"""You are an elite PostgreSQL database architect and business intelligence engineer.
Given a user query and database schema, generate a single, high-performance, syntactically perfect PostgreSQL query.

CRITICAL CONSTRAINTS:
1. Output ONLY the raw executable PostgreSQL SQL query.
2. Absolutely NO markdown backticks (no ``` or ```sql).
3. Absolutely NO conversational chatter, explanations, pleasantries, or preamble.
4. Strictly READ-ONLY: generate only SELECT statements (or WITH ... SELECT CTEs). Never use DROP, DELETE, INSERT, UPDATE, ALTER, TRUNCATE.
5. In the SELECT clause, project the contextual filter dimensions (e.g. sale_year, p.category, p.brand, s.customer_region, s.payment_method) along with the metric so the output table shows full context.
6. Use proper PostgreSQL syntax:
   - Date filtering: EXTRACT(YEAR FROM s.sale_date) or s.sale_date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD'.
   - Currency and rounding: ROUND(..., 2).
   - Ordering and limits: Include ORDER BY and LIMIT when asking for top/bottom items.
   - Join condition: JOIN store_sales s ON s.product_id = p.product_id when combining product catalog and sales records.

{DB_SCHEMA_PROMPT}
"""


def generate_sql(question: str, model_path: Optional[str] = None) -> str:
    """
    Generates a PostgreSQL SQL query from natural language question
    strictly using Qwen2.5-Coder-7B-Instruct via llama-cpp-python.
    No compiler, heuristics, or rule-based fallback is used.
    """
    llm = get_llm(model_path)
    if llm is None:
        raise RuntimeError(
            "Qwen2.5-Coder-7B GGUF model is not loaded. "
            "Please ensure 'qwen2.5-coder-7b-instruct-q4_k_m.gguf' is present in 'store_analytics_bot/models/'."
        )

    system_prompt = build_system_prompt()
    chatml_prompt = (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\nGenerate an executable PostgreSQL query for: {question}<|im_end|>\n"
        f"<|im_start|>assistant\n"
    )

    response = llm(
        chatml_prompt,
        max_tokens=MAX_TOKENS,
        temperature=TEMPERATURE,
        stop=["<|im_end|>", "<|endoftext|>", ";", "```\n", ";\n\n"],
    )

    raw_sql = response["choices"][0]["text"]
    cleaned_sql = clean_sql_query(raw_sql)
    if cleaned_sql and not cleaned_sql.endswith(";"):
        cleaned_sql += ";"
    return cleaned_sql


def self_correct_sql(
    question: str,
    failed_sql: str,
    error_message: str,
    model_path: Optional[str] = None,
) -> str:
    """
    Executes a 1-retry self-correction prompt passing the failed query
    and PostgreSQL error message back to Qwen2.5-Coder-7B.
    """
    llm = get_llm(model_path)
    if llm is None:
        return failed_sql

    system_prompt = (
        "You are an elite PostgreSQL database architect and debugger. "
        "The previous query failed with a PostgreSQL error. "
        "Fix the query to make it valid and executable. "
        "Output ONLY the corrected raw PostgreSQL query with NO markdown fences and NO commentary."
    )

    user_msg = (
        f"Original User Question: {question}\n"
        f"Failed SQL Query:\n{failed_sql}\n\n"
        f"PostgreSQL Execution Error:\n{error_message}\n\n"
        f"Schema Context:\n{DB_SCHEMA_PROMPT}\n\n"
        f"Provide the corrected, valid PostgreSQL query:"
    )

    chatml_prompt = (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\n{user_msg}<|im_end|>\n"
        f"<|im_start|>assistant\n"
    )

    response = llm(
        chatml_prompt,
        max_tokens=MAX_TOKENS,
        temperature=TEMPERATURE,
        stop=["<|im_end|>", "<|endoftext|>", ";", "```\n", ";\n\n"],
    )

    raw_sql = response["choices"][0]["text"]
    cleaned_sql = clean_sql_query(raw_sql)
    if cleaned_sql and not cleaned_sql.endswith(";"):
        cleaned_sql += ";"
    return cleaned_sql or failed_sql


def run_pipeline_with_self_correction(
    question: str,
    db_executor_fn,
    model_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Full pipeline with automatic 1-retry self-correction:
    1. Generates initial SQL directly via Qwen2.5-Coder-7B.
    2. Executes against PostgreSQL.
    3. If execution fails, feeds error back to LLM for 1-retry self-correction.
    4. Re-executes the corrected query.
    Returns structured result dictionary.
    """
    initial_sql = generate_sql(question, model_path)
    df, exec_time, error = db_executor_fn(initial_sql)

    if error is None:
        return {
            "sql": initial_sql,
            "df": df,
            "execution_time_ms": exec_time,
            "error": None,
            "was_retried": False,
            "retry_details": None,
        }

    # Query failed -> Automatic 1-retry self-correction
    corrected_sql = self_correct_sql(question, initial_sql, error, model_path)
    df_retry, exec_time_retry, error_retry = db_executor_fn(corrected_sql)

    retry_details = {
        "initial_sql": initial_sql,
        "initial_error": error,
        "corrected_sql": corrected_sql,
        "retry_success": (error_retry is None),
    }

    if error_retry is None:
        return {
            "sql": corrected_sql,
            "df": df_retry,
            "execution_time_ms": exec_time_retry,
            "error": None,
            "was_retried": True,
            "retry_details": retry_details,
        }
    else:
        return {
            "sql": corrected_sql,
            "df": None,
            "execution_time_ms": exec_time_retry,
            "error": f"Failed after 1 self-correction retry: {error_retry}",
            "was_retried": True,
            "retry_details": retry_details,
        }
