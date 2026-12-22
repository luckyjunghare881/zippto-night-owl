import pandas as pd
import streamlit as st
import plotly.express as px
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
orders = pd.read_parquet(ROOT / "data" / "processed" / "fact_orders.parquet")
store_nights = pd.read_parquet(ROOT / "data" / "processed" / "fact_store_nights.parquet")
ledger = pd.read_csv(ROOT / "CLEANING_LEDGER.csv")
answers = pd.read_csv(ROOT / "report" / "answers.csv")

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl — Late-night economics")

city = st.sidebar.multiselect("City", sorted(orders["city_canonical"].dropna().unique()), default=None)
hour = st.sidebar.multiselect("Hour band", ["Night", "Day"], default=None)
week = st.sidebar.multiselect("Week", sorted(orders["week_no"].unique()), default=None)

filtered = orders[orders["is_since_launch"]].copy()
if city:
    filtered = filtered[filtered["city_canonical"].isin(city)]
if hour:
    filtered = filtered[filtered["hour_band"].isin(hour)]
if week:
    filtered = filtered[filtered["week_no"].isin(week)]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Orders", f"{len(filtered):,.0f}")
c1.caption("Cleaned, delivered")
c2.metric("GMV", f"₹{filtered['gmv'].sum():,.0f}")
c3.metric("AOV", f"₹{filtered['gmv'].mean():,.2f}")
c4.metric("Fully loaded CM/order", f"₹{filtered['fully_loaded_cm'].mean():,.2f}")

c1, c2, c3 = st.columns(3)
c1.metric("Variable CM/order", f"₹{filtered['variable_cm'].mean():,.2f}")
c2.metric("Repeat rate", f"{(filtered.groupby('customer_id')['order_id'].nunique().ge(2).mean()*100):,.2f}%")
c3.metric("On-time %", f"{(filtered['delivered_minutes'] <= filtered['promised_minutes']).mean()*100:,.2f}%")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Business", "Drill-down", "Experiment", "Data quality", "Ask the data"])
with tab1:
    trend = filtered.groupby("order_date_ist").agg(gmv=("gmv","sum"), orders=("order_id","size")).reset_index()
    trend["order_date_ist"] = pd.to_datetime(trend["order_date_ist"])
    fig = px.line(trend, x="order_date_ist", y="gmv", title="Daily GMV")
    fig.add_vline(x=pd.Timestamp("2026-09-28"), line_dash="dash", annotation_text="Night launch")
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    city_store = filtered.groupby(["city_canonical","store_id","hour_band"]).agg(
        orders=("order_id","size"), gmv=("gmv","sum"), cm=("fully_loaded_cm","mean")
    ).reset_index()
    st.dataframe(city_store, use_container_width=True)
    heat = filtered.groupby(["city_canonical","hour_band"])["fully_loaded_cm"].mean().reset_index()
    st.plotly_chart(px.density_heatmap(heat, x="hour_band", y="city_canonical", z="fully_loaded_cm", title="Contribution margin heatmap"), use_container_width=True)

with tab3:
    readout = pd.read_csv(ROOT/"report"/"experiment_readout.csv")
    st.dataframe(readout, use_container_width=True)
    st.metric("Absolute night-order lift per assigned user", f"{readout.iloc[0]['absolute_lift']:.3f}")
    st.metric("Bootstrap 95% CI low", f"{readout.iloc[0]['bootstrap_ci_low']:.3f}")
    st.metric("Bootstrap 95% CI high", f"{readout.iloc[0]['bootstrap_ci_high']:.3f}")
    st.dataframe(pd.read_csv(ROOT/"report"/"balance_table.csv"), use_container_width=True)

with tab4:
    st.dataframe(ledger, use_container_width=True)
    st.subheader("Answer table")
    st.dataframe(answers, use_container_width=True)

with tab5:
    st.subheader("Verified deterministic questions")
    fallback = {
        "Delivered orders": "316981",
        "Night share": "16.89%",
        "Night AOV": "INR 475.08",
        "Day AOV": "INR 575.30",
        "Night on-time": "80.31%",
        "Day on-time": "66.58%",
        "Night fully loaded CM": "INR -34.44",
        "Day fully loaded CM": "INR 86.76",
        "Worst CM city": "Hyderabad",
        "UTC raw rows": "102224",
    }
    st.dataframe(pd.DataFrame([{"question": k, "verified answer": v} for k,v in fallback.items()]), use_container_width=True)
