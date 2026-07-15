import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px


BASE_DIR = Path.home() / "freshfleet_batch"
DATA_FILE = BASE_DIR / "dashboard_data.json"
EXPORT_SCRIPT = BASE_DIR / "export_oracle_dashboard_json.py"


def run_export():
    completed = subprocess.run(
        [sys.executable, str(EXPORT_SCRIPT)],
        capture_output=True,
        text=True,
        timeout=60,
    )

    if completed.returncode != 0:
        st.error("Oracle export failed.")
        st.code(completed.stderr or completed.stdout)
        st.stop()


def load_dashboard_data():
    if not DATA_FILE.exists():
        run_export()

    with open(DATA_FILE, "r") as f:
        payload = json.load(f)

    data = payload["data"]

    return {
        "generated_at": payload["generated_at"],
        "executive": pd.DataFrame(data.get("executive", [])),
        "risk": pd.DataFrame(data.get("risk", [])),
        "sales_product": pd.DataFrame(data.get("sales_product", [])),
        "sales_restaurant": pd.DataFrame(data.get("sales_restaurant", [])),
        "lost_demand": pd.DataFrame(data.get("lost_demand", [])),
        "actions": pd.DataFrame(data.get("actions", [])),
    }


def get_int(row, column):
    value = row.get(column)

    if value is None or pd.isna(value):
        return 0

    return int(value)


def get_float(row, column):
    value = row.get(column)

    if value is None or pd.isna(value):
        return 0.0

    return float(value)


st.set_page_config(
    page_title="FreshFleet Executive Dashboard",
    layout="wide",
)

st.title("FreshFleet Executive Dashboard")
st.caption("Oracle GoldenGate → Oracle DWH → Local JSON Snapshot → Streamlit")

if st.button("Refresh data from Oracle"):
    run_export()
    st.rerun()

payload = load_dashboard_data()

st.caption(f"Last Oracle snapshot: {payload['generated_at']}")

kpi_df = payload["executive"]
risk_df = payload["risk"]
sales_product_df = payload["sales_product"]
sales_restaurant_df = payload["sales_restaurant"]
lost_df = payload["lost_demand"]
actions_df = payload["actions"]

if kpi_df.empty:
    st.warning("No data available yet in Oracle DWH.")
    st.stop()

# -----------------------------
# Executive KPIs
# -----------------------------
st.header("Executive KPIs")

kpi = kpi_df.iloc[0]

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Orders", get_int(kpi, "TOTAL_ORDERS"))
col2.metric("Total Revenue", f"{get_float(kpi, 'TOTAL_REVENUE'):,.2f} €")
col3.metric("Units Sold", get_int(kpi, "TOTAL_UNITS_SOLD"))
col4.metric("Actions Required", get_int(kpi, "ACTIONS_REQUIRED"))

col5, col6, col7, col8 = st.columns(4)

col5.metric("Stock Alerts", get_int(kpi, "STOCK_ALERTS"))
col6.metric("Critical Stock", get_int(kpi, "CRITICAL_STOCK_ALERTS"))
col7.metric("Expiry Alerts", get_int(kpi, "EXPIRY_ALERTS"))
col8.metric("Lost Units", get_int(kpi, "LOST_UNITS"))

st.divider()

# -----------------------------
# Inventory Risk
# -----------------------------
st.header("Inventory & Freshness Risk")

left, right = st.columns([2, 1])

with left:
    st.subheader("Risk Action List")
    st.dataframe(risk_df, width="stretch")

with right:
    if not risk_df.empty and "BUSINESS_PRIORITY" in risk_df.columns:
        priority_chart = (
            risk_df.groupby("BUSINESS_PRIORITY")
            .size()
            .reset_index(name="COUNT")
        )

        fig_priority = px.bar(
            priority_chart,
            x="BUSINESS_PRIORITY",
            y="COUNT",
            title="Business Priority Distribution",
        )

        st.plotly_chart(fig_priority, width="stretch")

st.divider()

# -----------------------------
# Sales Analysis
# -----------------------------
st.header("Sales Performance")

col_sales_1, col_sales_2 = st.columns(2)

with col_sales_1:
    st.subheader("Revenue by Product")

    if not sales_product_df.empty:
        fig_product = px.bar(
            sales_product_df,
            x="PRODUCT_NAME",
            y="REVENUE",
            title="Revenue by Product",
        )
        st.plotly_chart(fig_product, width="stretch")

    st.dataframe(sales_product_df, width="stretch")

with col_sales_2:
    st.subheader("Revenue by Restaurant")

    if not sales_restaurant_df.empty:
        fig_restaurant = px.bar(
            sales_restaurant_df,
            x="RESTAURANT_NAME",
            y="REVENUE",
            title="Revenue by Restaurant",
        )
        st.plotly_chart(fig_restaurant, width="stretch")

    st.dataframe(sales_restaurant_df, width="stretch")

st.divider()

# -----------------------------
# Lost Demand
# -----------------------------
st.header("Lost Demand")

if lost_df.empty:
    st.success("No lost demand detected.")
else:
    col_lost_1, col_lost_2 = st.columns([1, 2])

    with col_lost_1:
        if "PRODUCT_NAME" in lost_df.columns and "REQUESTED_QTY" in lost_df.columns:
            lost_by_product = (
                lost_df.groupby("PRODUCT_NAME")["REQUESTED_QTY"]
                .sum()
                .reset_index()
                .sort_values("REQUESTED_QTY", ascending=False)
            )

            fig_lost = px.bar(
                lost_by_product,
                x="PRODUCT_NAME",
                y="REQUESTED_QTY",
                title="Lost Units by Product",
            )

            st.plotly_chart(fig_lost, width="stretch")

    with col_lost_2:
        st.subheader("Lost Demand Detail")
        st.dataframe(lost_df, width="stretch")

st.divider()

# -----------------------------
# Operational Actions
# -----------------------------
st.header("Operational Actions")
st.dataframe(actions_df, width="stretch")
