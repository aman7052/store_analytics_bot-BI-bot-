"""
Enterprise Text-to-SQL & Analytics BI Bot - Visualization Engine
Heuristic auto-visualization using Plotly and Streamlit components:
- Single Value: KPI Metric Card
- <= 7 Categories: Donut / Pie Chart
- > 7 Categories: Horizontal / Vertical Bar Chart
- Date / Time Series: Line / Area Trend Chart
- Multi-column Matrix: Interactive Data Table & CSV Export
"""

import re
from typing import Tuple, Dict, Any, Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def format_currency_or_number(val: Any, col_name: str = "") -> str:
    """Formats numeric values intelligently as currency, integer with commas, or percentages."""
    if val is None or pd.isna(val):
        return "N/A"

    col_lower = str(col_name).lower()
    is_currency = any(kw in col_lower for kw in ["profit", "sales", "revenue", "amount", "price", "cost"])
    is_percent = any(kw in col_lower for kw in ["discount", "rate", "percent", "margin", "pct"])

    try:
        num = float(val)
    except (ValueError, TypeError):
        return str(val)

    if is_percent:
        return f"{num:.2f}%"

    prefix = "$" if is_currency else ""

    abs_num = abs(num)
    if abs_num >= 1_000_000_000:
        return f"{prefix}{num / 1_000_000_000:.2f}B"
    elif abs_num >= 1_000_000:
        return f"{prefix}{num / 1_000_000:.2f}M"
    elif abs_num >= 10_000:
        return f"{prefix}{num / 1_000:.1f}K"
    elif num.is_integer() and not is_currency:
        return f"{int(num):,}"
    else:
        return f"{prefix}{num:,.2f}"


def is_date_or_time_column(series: pd.Series, col_name: str) -> bool:
    """Determines if a column represents temporal/date series data."""
    col_lower = str(col_name).lower()
    if any(kw in col_lower for kw in ["date", "year", "month", "day", "quarter", "period", "sale_month"]):
        return True

    if pd.api.types.is_datetime64_any_dtype(series):
        return True

    # Check if string matches YYYY-MM or YYYY-MM-DD
    if pd.api.types.is_object_dtype(series):
        sample = series.dropna().astype(str).head(10)
        if len(sample) > 0 and all(re.match(r"^\d{4}(-\d{2})?(-\d{2})?$", val.strip()) for val in sample):
            return True

    return False


def determine_visualization(df: pd.DataFrame, question: str = "") -> Dict[str, Any]:
    """
    Applies strict heuristic rules to select and build the best Plotly visual.
    Returns a dictionary containing:
    - type: 'metric' | 'pie' | 'bar' | 'line' | 'table'
    - fig: Plotly figure (if chart)
    - metric_data: dict (if single value KPI)
    - df: original dataframe
    - summary: textual summary string
    """
    if df is None or df.empty:
        return {
            "type": "empty",
            "fig": None,
            "metric_data": None,
            "df": df,
            "summary": "No data returned for this query.",
        }

    rows, cols = df.shape
    col_names = list(df.columns)

    # Separate numeric, categorical, and date columns
    numeric_cols = []
    categorical_cols = []
    date_cols = []

    for col in col_names:
        if is_date_or_time_column(df[col], col):
            date_cols.append(col)
        elif pd.api.types.is_numeric_dtype(df[col]):
            numeric_cols.append(col)
        else:
            categorical_cols.append(col)

    # -------------------------------------------------------------
    # RULE 1: Single Value / Single Record KPI Metric Card
    # -------------------------------------------------------------
    if rows == 1 and len(numeric_cols) >= 1:
        num_col = numeric_cols[-1]
        val = df.iloc[0][num_col]
        formatted = format_currency_or_number(val, num_col)

        # Context attributes from non-numeric or year columns
        context_items = []
        for c in col_names:
            if c != num_col:
                clean_name = "Year" if "year" in c.lower() else c.replace("_", " ").title()
                context_items.append(f"{clean_name}: {df.iloc[0][c]}")

        label = num_col.replace("_", " ").title()
        if context_items:
            label += f" ({' | '.join(context_items)})"

        summary_parts = []
        for c in col_names:
            if c != num_col:
                clean_name = "Year" if "year" in c.lower() else c.replace("_", " ").title()
                summary_parts.append(f"**{clean_name}** = **{df.iloc[0][c]}**")
        summary_intro = f"For {', '.join(summary_parts)}, the " if summary_parts else "The "
        summary = f"{summary_intro}calculated **{num_col.replace('_', ' ').title()}** is **{formatted}**."

        return {
            "type": "metric",
            "fig": None,
            "metric_data": {
                "label": label,
                "value": formatted,
                "raw_value": val,
            },
            "df": df,
            "summary": summary,
        }

    # -------------------------------------------------------------
    # RULE 4: Date/Time Series Data -> Interactive Line / Area or Bar Chart
    # -------------------------------------------------------------
    if len(date_cols) >= 1 and len(numeric_cols) >= 1:
        date_col = date_cols[0]
        num_col = numeric_cols[0]

        # Sort chronologically
        df_sorted = df.sort_values(by=date_col)

        if rows <= 4:
            # For 2-4 discrete years/periods, a bar chart comparison is clearer than a 2-point line
            df_display = df_sorted.copy()
            df_display[date_col] = df_display[date_col].astype(str)
            fig = px.bar(
                df_display,
                x=date_col,
                y=num_col,
                text_auto=".2s",
                title=f"Comparison: {num_col.replace('_', ' ').title()} by {date_col.replace('_', ' ').title()}",
                template="plotly_white",
                color=num_col,
                color_continuous_scale="Blues",
            )
            fig.update_layout(
                margin=dict(l=40, r=40, t=50, b=40),
                coloraxis_showscale=False,
            )
            items_str = ", ".join([f"**{row[date_col]}**: {format_currency_or_number(row[num_col], num_col)}" for _, row in df_sorted.iterrows()])
            total_sum = format_currency_or_number(df_sorted[num_col].sum(), num_col)
            summary = (
                f"Comparison across {rows} periods ({items_str}). "
                f"Combined Total: **{total_sum}**."
            )
            return {
                "type": "bar",
                "fig": fig,
                "metric_data": None,
                "df": df,
                "summary": summary,
            }

        fig = px.line(
            df_sorted,
            x=date_col,
            y=numeric_cols,
            markers=True,
            title=f"Trend Analysis: {', '.join([c.replace('_', ' ').title() for c in numeric_cols])} over {date_col.replace('_', ' ').title()}",
            labels={c: c.replace("_", " ").title() for c in col_names},
            template="plotly_white",
        )

        fig.update_layout(
            hovermode="x unified",
            margin=dict(l=40, r=40, t=60, b=40),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        fig.update_traces(line=dict(width=3), marker=dict(size=7))

        summary = (
            f"Visualizing time-series trend of **{num_col.replace('_', ' ').title()}** "
            f"across {rows} periods from **{df_sorted[date_col].iloc[0]}** to **{df_sorted[date_col].iloc[-1]}**."
        )

        return {
            "type": "line",
            "fig": fig,
            "metric_data": None,
            "df": df,
            "summary": summary,
        }

    # -------------------------------------------------------------
    # RULE 2: Categorical Breakdown (<= 7 categories) -> Donut Chart
    # -------------------------------------------------------------
    if len(categorical_cols) >= 1 and len(numeric_cols) >= 1 and rows <= 7:
        cat_col = categorical_cols[0]
        num_col = numeric_cols[0]

        fig = px.pie(
            df,
            names=cat_col,
            values=num_col,
            hole=0.45,
            title=f"Distribution of {num_col.replace('_', ' ').title()} by {cat_col.replace('_', ' ').title()}",
            template="plotly_white",
            color_discrete_sequence=px.colors.qualitative.Prism,
        )

        fig.update_traces(
            textposition="inside",
            textinfo="percent+label",
            hovertemplate="<b>%{label}</b><br>Value: %{value:$,.2f}<br>Share: %{percent}<extra></extra>",
        )
        fig.update_layout(
            margin=dict(l=30, r=30, t=50, b=30),
            legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
        )

        top_row = df.sort_values(by=num_col, ascending=False).iloc[0]
        summary = (
            f"Breakdown across {rows} categories. Top contributor is **{top_row[cat_col]}** "
            f"with **{format_currency_or_number(top_row[num_col], num_col)}**."
        )

        return {
            "type": "pie",
            "fig": fig,
            "metric_data": None,
            "df": df,
            "summary": summary,
        }

    # -------------------------------------------------------------
    # RULE 3: Categorical Comparison (> 7 categories or top-N) -> Bar Chart
    # -------------------------------------------------------------
    if len(categorical_cols) >= 1 and len(numeric_cols) >= 1:
        cat_col = categorical_cols[0]
        num_col = numeric_cols[0]

        # If more than 10 categories, use horizontal bars for better readability
        use_horizontal = rows > 10

        if use_horizontal:
            # Sort so largest appears on top in horizontal chart
            df_sorted = df.sort_values(by=num_col, ascending=True)
            fig = px.bar(
                df_sorted,
                x=num_col,
                y=cat_col,
                orientation="h",
                title=f"Comparison: {num_col.replace('_', ' ').title()} by {cat_col.replace('_', ' ').title()}",
                text_auto=".2s",
                template="plotly_white",
                color=num_col,
                color_continuous_scale="Tealgrn",
            )
            fig.update_layout(yaxis=dict(autorange=True))
        else:
            df_sorted = df.sort_values(by=num_col, ascending=False)
            fig = px.bar(
                df_sorted,
                x=cat_col,
                y=num_col,
                title=f"Comparison: {num_col.replace('_', ' ').title()} by {cat_col.replace('_', ' ').title()}",
                text_auto=".2s",
                template="plotly_white",
                color=num_col,
                color_continuous_scale="Blues",
            )

        fig.update_layout(
            margin=dict(l=40, r=40, t=50, b=40),
            coloraxis_showscale=False,
        )

        top_item = df.sort_values(by=num_col, ascending=False).iloc[0]
        summary = (
            f"Comparison of {rows} items. Highest rank: **{top_item[cat_col]}** "
            f"at **{format_currency_or_number(top_item[num_col], num_col)}**."
        )

        return {
            "type": "bar",
            "fig": fig,
            "metric_data": None,
            "df": df,
            "summary": summary,
        }

    # -------------------------------------------------------------
    # RULE 5: Multi-column Matrix / Records -> Data Table
    # -------------------------------------------------------------
    return {
        "type": "table",
        "fig": None,
        "metric_data": None,
        "df": df,
        "summary": f"Retrieved **{rows}** records with **{cols}** columns.",
    }

