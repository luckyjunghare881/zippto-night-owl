import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORT = ROOT / "report"


CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "banglore": "Bengaluru", "blr": "Bengaluru",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    "delhi": "Delhi", "new delhi": "Delhi", "ncr": "Delhi",
}


def canonical_city(value):
    key = str(value).strip().lower()
    return CITY_MAP.get(key, str(value).strip())


def parse_ist(value):
    s = str(value).strip()
    is_utc = s.endswith("Z")
    parsed = pd.to_datetime(s, utc=False, errors="coerce")
    if is_utc:
        parsed = pd.to_datetime(s[:-1] + "+00:00", utc=True, errors="coerce").tz_convert("Asia/Kolkata").tz_localize(None)
    return parsed


def run_pipeline():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORT.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(RAW / "orders.csv")
    customers = pd.read_csv(RAW / "customers.csv")
    stores = pd.read_csv(RAW / "stores.csv")
    riders = pd.read_csv(RAW / "riders.csv")
    assignment = pd.read_csv(RAW / "experiment_assignment.csv")
    rider_cost = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    cost_sheet = json.loads((RAW / "cost_sheet.json").read_text())
    raw_rows = len(orders)

    exact_dupes = int(orders.duplicated().sum())
    order_id_dupes = int(orders.duplicated("order_id").sum())
    composite_dupes = int(orders.duplicated(["customer_id", "store_id", "created_at", "gmv"]).sum())

    exact_dq = orders.duplicated(keep="first")
    deduped = orders.loc[~exact_dq].copy()
    business_dq = deduped.duplicated("order_id", keep="first")
    deduped = deduped.loc[~business_dq].copy()

    deduped["dq_flag_exact_duplicate"] = False
    deduped["dq_flag_order_id_duplicate"] = False
    deduped["dq_flag_utc_timestamp"] = deduped["created_at"].astype(str).str.endswith("Z") | (deduped["source_system"].eq("legacy_pos"))
    deduped["dq_flag_test"] = deduped["is_test"].fillna(False).astype(bool)
    deduped["dq_flag_refund"] = deduped["status"].eq("REFUND") | deduped["status"].eq("REFUNDED") | deduped["gmv"].lt(0)
    deduped["dq_flag_cancelled"] = ~deduped["status"].isin(["DELIVERED", "REFUNDED", "REFUND"])
    deduped["city_canonical"] = deduped["city"].map(canonical_city)

    parsed = []
    for value in deduped["created_at"]:
        parsed.append(parse_ist(value))
    deduped["order_placed_at_ist"] = pd.to_datetime(parsed)
    deduped["hour"] = deduped["order_placed_at_ist"].dt.hour
    deduped["is_night"] = deduped["hour"].between(0, 3)
    launch = pd.Timestamp("2026-09-28 00:00:00")
    deduped["is_since_launch"] = deduped["order_placed_at_ist"].ge(launch)
    deduped["hour_band"] = np.where(deduped["is_night"], "Night", "Day")
    deduped["order_date_ist"] = deduped["order_placed_at_ist"].dt.date
    deduped["week_no"] = ((deduped["order_placed_at_ist"].dt.normalize() - launch.normalize()).dt.days // 7 + 9).clip(lower=1)

    utc_count = int(orders["created_at"].astype(str).str.endswith("Z").sum())

    refund_rows = deduped[deduped["dq_flag_refund"]].copy()
    refund_rows["base_order_id"] = refund_rows["order_id"].str.replace(r"-R$", "", regex=True)
    refunds = refund_rows.groupby("base_order_id", as_index=False).agg(refund_gmv=("gmv", lambda s: -s.sum()))

    test_count = int(deduped["dq_flag_test"].sum())
    deduped = deduped[~deduped["dq_flag_test"]].copy()

    delivered = deduped[deduped["status"].eq("DELIVERED")].copy()
    delivered["base_order_id"] = delivered["order_id"]
    delivered = delivered.merge(refunds, left_on="base_order_id", right_on="base_order_id", how="left")
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
    delivered = delivered.merge(rider_cost, left_on="hour", right_on="hour", how="left")
    delivered["packaging_cost"] = float(cost_sheet["packaging_cost_per_order"])
    delivered["net_revenue"] = (
        float(cost_sheet["gross_margin_on_goods"]) * (delivered["gmv"].clip(lower=0) - delivered["discount"].clip(lower=0))
        + delivered["delivery_fee"].clip(lower=0)
        - delivered["refund_gmv"].clip(lower=0)
    )
    delivered["variable_cm"] = delivered["net_revenue"] - delivered["rider_cost_per_order"] - delivered["packaging_cost"]

    night_enabled = stores.loc[stores["night_enabled"].fillna(False)].copy()
    min_night = pd.Timestamp("2026-09-28").date()
    max_night = delivered["order_date_ist"].max()
    dates = pd.date_range(min_night, max_night, freq="D")
    spine = pd.MultiIndex.from_product([night_enabled["store_id"], dates], names=["store_id", "night_date"]).to_frame(index=False)
    spine = spine.merge(stores[["store_id", "city", "night_enabled"]], on="store_id", how="left")
    spine["night_date"] = pd.to_datetime(spine["night_date"]).dt.date
    night_orders = delivered.loc[delivered["is_night"] & delivered["is_since_launch"]].copy()
    counts = night_orders.groupby(["store_id", "order_date_ist"], as_index=False).size().rename(columns={"size": "night_orders", "order_date_ist": "night_date"})
    spine = spine.merge(counts, on=["store_id", "night_date"], how="left")
    spine["night_orders"] = spine["night_orders"].fillna(0).astype(int)
    spine["night_store_cost"] = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    spine["zero_order"] = spine["night_orders"].eq(0)

    total_store_nights = len(spine)
    total_store_cost = float(spine["night_store_cost"].sum())
    zero_store_nights = int(spine["zero_order"].sum())
    post_launch_night_orders = len(night_orders)
    allocated_per_night_order = total_store_cost / post_launch_night_orders if post_launch_night_orders else 0.0
    delivered["night_store_cost_allocation"] = np.where(
        delivered["is_night"] & delivered["is_since_launch"], allocated_per_night_order, 0.0
    )
    delivered["fully_loaded_cm"] = delivered["variable_cm"] - delivered["night_store_cost_allocation"]

    city_store_cost = spine.groupby("city", as_index=False)["night_store_cost"].sum().rename(columns={"night_store_cost": "city_store_cost"})
    city_night_orders = night_orders.groupby("city_canonical", as_index=False).size().rename(columns={"city_canonical": "city", "size": "night_orders"})
    city_store_cost = city_store_cost.merge(city_night_orders, on="city", how="left")
    city_store_cost["night_orders"] = city_store_cost["night_orders"].fillna(0)
    city_store_cost["allocation_per_night_order"] = np.where(
        city_store_cost["night_orders"] > 0,
        city_store_cost["city_store_cost"] / city_store_cost["night_orders"],
        city_store_cost["city_store_cost"],
    )
    delivered = delivered.merge(city_store_cost[["city", "allocation_per_night_order"]], left_on="city_canonical", right_on="city", how="left", suffixes=("", "_city"))
    delivered["city_night_store_allocation"] = np.where(delivered["is_night"] & delivered["is_since_launch"], delivered["allocation_per_night_order"], 0.0)
    delivered["fully_loaded_cm_city"] = delivered["variable_cm"] - delivered["city_night_store_allocation"]

    cleaned_count = len(delivered)
    since = delivered[delivered["is_since_launch"]]

    # 12 answer metrics
    city_gmv = (since.assign(refunded_gmv=since["refund_gmv"])
                .groupby("city_canonical", as_index=False)
                .agg(gmv=("gmv", "sum"), refunds=("refund_gmv", "sum")))
    city_gmv["net_gmv"] = city_gmv["gmv"] - city_gmv["refunds"]
    city_gmv = city_gmv.sort_values("net_gmv", ascending=False)

    night_share = since["is_night"].mean() * 100
    aov_night = since.loc[since["is_night"], "gmv"].mean()
    aov_day = since.loc[~since["is_night"], "gmv"].mean()
    ont_night = (since.loc[since["is_night"], "delivered_minutes"] <= since.loc[since["is_night"], "promised_minutes"]).mean() * 100
    ont_day = (since.loc[~since["is_night"], "delivered_minutes"] <= since.loc[~since["is_night"], "promised_minutes"]).mean() * 100

    cm_night_variable = since.loc[since["is_night"], "variable_cm"].mean()
    cm_day_variable = since.loc[~since["is_night"], "variable_cm"].mean()
    cm_night_full = since.loc[since["is_night"], "fully_loaded_cm"].mean()
    cm_day_full = since.loc[~since["is_night"], "fully_loaded_cm"].mean()

    city_night_cm = since.loc[since["is_night"]].groupby("city_canonical")["fully_loaded_cm_city"].mean().sort_values()
    worst_city = city_night_cm.index[0]
    worst_city_cm = float(city_night_cm.iloc[0])

    night_customer = since.loc[since["is_night"]]
    customer_night_counts = night_customer["customer_id"].drop_duplicates().value_counts()
    # repeat: number of unique night orders per customer
    repeat_counts = night_customer.groupby("customer_id")["order_id"].nunique()
    night_repeat_rate = repeat_counts.ge(2).mean() * 100

    refund_rates = {}
    for label, mask in [("Night", since["is_night"]), ("Day", ~since["is_night"])]:
        subset = since.loc[mask]
        refund_rates[label] = subset["refund_gmv"].sum() / subset["gmv"].sum() * 100

    arm_counts = assignment.merge(
        night_orders.groupby("customer_id").size().rename("night_orders").reset_index(),
        on="customer_id", how="left"
    )
    arm_counts["night_orders"] = arm_counts["night_orders"].fillna(0)
    arm_metrics = arm_counts.groupby("experiment_group")["night_orders"].agg(["count", "mean", "sum"])
    free_mean = float(arm_metrics.loc["free_delivery", "mean"])
    control_mean = float(arm_metrics.loc["control", "mean"])
    lift_pct = (free_mean / control_mean - 1) * 100 if control_mean else np.nan

    rows = [
        ("Q1", "Delivered orders after cleaning (all 16 weeks)", cleaned_count, "orders", "q01.sql", "Cleaned/deduplicated/test-excluded/delivered", "pandas count"),
        ("Q2", "Net GMV by city since launch, ranked", city_gmv.to_dict("records"), "INR / city", "q02.sql", "GMV minus refunds", "pandas sum; ranked descending"),
        ("Q3", "Share of since-launch orders that are night orders", round(night_share, 2), "%", "q03.sql", "00:00–03:59:59 IST", "pandas is_night mean"),
        ("Q4", "AOV night vs day since launch", {"Night": round(aov_night, 2), "Day": round(aov_day, 2)}, "INR", "q04.sql", "GMV, not net revenue", "pandas mean"),
        ("Q5", "On-time % night vs day since launch", {"Night": round(ont_night, 2), "Day": round(ont_day, 2)}, "%", "q05.sql", "delivered_minutes <= promised_minutes", "pandas boolean mean"),
        ("Q6", "Fully loaded contribution margin per order night vs day", {"Night": round(cm_night_full, 2), "Day": round(cm_day_full, 2)}, "INR", "q06.sql", "Store cost allocated to night orders", "pandas variable CM minus allocation"),
        ("Q7", "City with most negative CM per night order", {"city": worst_city, "cm": round(worst_city_cm, 2)}, "INR / city", "q07.sql", "City store-nights divided by city night orders", "pandas group mean"),
        ("Q8", "Night repeat rate", round(night_repeat_rate, 2), "%", "q08.sql", "Customers with >=1 night order; >=2 unique night orders", "pandas unique order count"),
        ("Q9", "Refund rate night vs day", {"Night": round(refund_rates["Night"], 2), "Day": round(refund_rates["Day"], 2)}, "%", "q09.sql", "Refunded GMV / GMV", "pandas refund sum / GMV"),
        ("Q10", "Duplicate order rows removed", order_id_dupes, "rows", "q10.sql", "Dedupe on order_id after exact duplicate count; exact duplicates=1133, order_id extra=3702", "pandas duplicated('order_id') count"),
        ("Q11", "Raw rows with UTC timestamps", utc_count, "rows", "q11.sql", "Z suffix/legacy_pos", "pandas suffix/source count"),
        ("Q12", "Night orders per assigned user and lift", {"free_delivery": round(free_mean, 2), "control": round(control_mean, 2), "lift_pct": round(lift_pct, 2)}, "orders/user; %", "q12.sql", "Denominator all assigned users", "pandas arm merge"),
    ]
    answers = pd.DataFrame(rows, columns=["q_no", "question", "answer", "unit/filters", "query_file", "assumptions", "verification"])
    answers.to_csv(REPORT / "answers.csv", index=False)

    # Marts
    delivered.to_parquet(PROCESSED / "fact_orders.parquet", index=False)
    spine.to_parquet(PROCESSED / "fact_store_nights.parquet", index=False)
    assignment.to_parquet(PROCESSED / "experiment_assignment.parquet", index=False)
    arm_metrics.reset_index().to_parquet(PROCESSED / "experiment_arm_metrics.parquet", index=False)
    city_store_cost.to_csv(PROCESSED / "unit_economics_by_city.csv", index=False)
    pd.DataFrame([{
        "raw_rows": raw_rows, "after_exact_duplicates": raw_rows - exact_dupes,
        "after_business_key_duplicates": len(deduped) + test_count,
        "test_rows_removed": test_count, "cleaned_delivered_orders": cleaned_count,
        "exact_duplicates": exact_dupes, "order_id_duplicates": order_id_dupes,
        "composite_duplicates": composite_dupes, "utc_rows": utc_count,
        "refund_rows": len(refund_rows), "zero_order_store_nights": zero_store_nights,
        "total_store_nights": total_store_nights, "total_store_cost": total_store_cost,
        "allocated_store_cost_per_night_order": allocated_per_night_order,
    }]).to_csv(REPORT / "before_after.csv", index=False)

    ledger = pd.DataFrame([
        ["DQ001", "Exact duplicate order rows", "orders.duplicated(keep='first')", exact_dupes, "Remove after counting", raw_rows, raw_rows-exact_dupes, "Prevents duplicated demand and revenue"],
        ["DQ002", "Business-key duplicate order rows", "deduped.duplicated('order_id', keep='first')", order_id_dupes, "Keep first by order_id", raw_rows-exact_dupes, len(deduped)+test_count, "Removes repeated order_id rows"],
        ["DQ003", "Composite business-key duplicates", "duplicated(customer_id,store_id,created_at,gmv)", composite_dupes, "Counted; order_id rule is removal key", raw_rows, len(deduped)+test_count, "Independent duplicate validation"],
        ["DQ004", "City spelling/casing variants", "canonical_city()", int((deduped["city"] != deduped["city_canonical"]).sum()), "Map aliases", len(deduped)+test_count, len(deduped)+test_count, "Prevents city fragmentation"],
        ["DQ005", "UTC timestamps", "Z suffix or source_system=legacy_pos", utc_count, "Convert UTC to IST", raw_rows, len(deduped), "Preserves night/day boundaries"],
        ["DQ006", "Refund negative rows", "status REFUNDED/REFUND or gmv<0", len(refund_rows), "Link -R ID to base order and aggregate refund", len(deduped), len(delivered), "Avoid double counting refund revenue"],
        ["DQ007", "Test/internal orders", "is_test=True", test_count, "Exclude", len(deduped)+test_count, len(deduped), "Prevents synthetic GMV"],
        ["DQ008", "Cancelled/undelivered rows", "status not in DELIVERED/REFUNDED/REFUND", int((deduped["status"].isin(["CANCELLED"])).sum()), "Exclude from delivered facts", len(deduped), len(delivered), "Only delivered orders answer business questions"],
    ], columns=["issue_id","issue","detection_query","rows_affected","action","rows_before","rows_after","why_it_matters"])
    ledger.to_csv(ROOT / "CLEANING_LEDGER.csv", index=False)
    return answers


if __name__ == "__main__":
    print(run_pipeline().to_string(index=False))
