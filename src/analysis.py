import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
REPORT = ROOT / "report"


def boot_ci(a, b, seed=20260928, n=5000):
    rng = np.random.default_rng(seed)
    diffs = rng.choice(a, (n, len(a)), replace=True).mean(axis=1) - rng.choice(b, (n, len(b)), replace=True).mean(axis=1)
    return float(np.quantile(diffs, .025)), float(np.quantile(diffs, .975)), diffs


def run_analysis():
    orders = pd.read_parquet(PROCESSED / "fact_orders.parquet")
    store_nights = pd.read_parquet(PROCESSED / "fact_store_nights.parquet")
    assignment = pd.read_parquet(PROCESSED / "experiment_assignment.parquet")
    since = orders[orders["is_since_launch"]].copy()
    launch_night = since[since["is_night"]]

    arm = assignment.merge(
        launch_night.groupby("customer_id").size().rename("night_orders").reset_index(),
        on="customer_id", how="left")
    arm["night_orders"] = arm["night_orders"].fillna(0)
    arm["exposure_days"] = 57

    f = arm.loc[arm["experiment_group"].eq("free_delivery"), "night_orders"].to_numpy()
    c = arm.loc[arm["experiment_group"].eq("control"), "night_orders"].to_numpy()
    diff = f.mean() - c.mean()
    welch = stats.ttest_ind(f, c, equal_var=False)
    ci_lo, ci_hi, boot = boot_ci(f, c)
    rel = diff / c.mean() * 100
    mann = stats.mannwhitneyu(f, c, alternative="two-sided")

    counts = arm["experiment_group"].value_counts()
    chi = stats.chisquare([counts["free_delivery"], counts["control"]])

    pre = pd.to_datetime(pd.Timestamp("2026-09-28"))
    raw_customers = pd.read_csv(ROOT / "data" / "raw" / "customers.csv")
    raw_orders = pd.read_csv(ROOT / "data" / "raw" / "orders.csv")
    raw_orders["dt"] = pd.to_datetime(raw_orders["created_at"].astype(str).str.replace("Z$", "", regex=True), utc=False, errors="coerce")
    raw_orders["dt"] = raw_orders["dt"] + raw_orders["created_at"].astype(str).str.endswith("Z").map({True: pd.Timedelta(hours=5, minutes=30), False: pd.Timedelta(0)})
    pre_orders = raw_orders[raw_orders["dt"] < pre]
    pre_metrics = pre_orders.groupby("customer_id").agg(pre_order_count=("order_id", "nunique"), pre_gmv=("gmv", "sum"))
    arm = arm.merge(pre_metrics, on="customer_id", how="left").merge(raw_customers, on="customer_id", how="left")
    arm["pre_order_count"] = arm["pre_order_count"].fillna(0)
    arm["pre_gmv"] = arm["pre_gmv"].fillna(0)
    arm["tenure_days"] = (pre - pd.to_datetime(arm["signup_date"])).dt.days

    balance_rows = []
    for arm_name, g in arm.groupby("experiment_group"):
        balance_rows.append({
            "experiment_group": arm_name,
            "users": len(g),
            "pre_order_count_mean": g["pre_order_count"].mean(),
            "pre_gmv_mean": g["pre_gmv"].mean(),
            "tenure_days_mean": g["tenure_days"].mean(),
        })
    balance = pd.DataFrame(balance_rows)

    # Weekly ITT effect
    weekly = launch_night.merge(assignment, on="customer_id", how="left")
    weekly["week_no"] = weekly["week_no"].astype(int)
    effects = []
    for week, g in weekly.groupby("week_no"):
        totals = g.groupby("experiment_group").size()
        users = assignment.groupby("experiment_group").size()
        fm = totals.get("free_delivery", 0) / users.get("free_delivery", 1)
        cm = totals.get("control", 0) / users.get("control", 1)
        effects.append((week, fm-cm))
    novelty = pd.DataFrame(effects, columns=["week_no", "effect"])
    novelty.to_csv(REPORT / "novelty_effect.csv", index=False)

    # Secondary metrics
    arm["converted"] = arm["night_orders"].gt(0)
    arm["day_orders"] = arm["customer_id"].map(
        since.loc[~since["is_night"]].groupby("customer_id").size()
    ).fillna(0)
    secondary = pd.DataFrame({
        "metric": ["conversion", "frequency_per_ordering_user", "day_orders_per_user"],
        "free_delivery": [
            arm.loc[arm["experiment_group"].eq("free_delivery"), "converted"].mean(),
            arm.loc[(arm["experiment_group"].eq("free_delivery")) & arm["converted"], "night_orders"].mean(),
            arm.loc[arm["experiment_group"].eq("free_delivery"), "day_orders"].mean(),
        ],
        "control": [
            arm.loc[arm["experiment_group"].eq("control"), "converted"].mean(),
            arm.loc[(arm["experiment_group"].eq("control")) & arm["converted"], "night_orders"].mean(),
            arm.loc[arm["experiment_group"].eq("control"), "day_orders"].mean(),
        ],
    })

    std_night = arm.groupby("experiment_group")["night_orders"].std(ddof=1)
    se = np.sqrt(std_night["free_delivery"]**2/counts["free_delivery"] + std_night["control"]**2/counts["control"])

    readout = pd.DataFrame([{
        "free_users": counts["free_delivery"],
        "control_users": counts["control"],
        "free_mean_night_orders": f.mean(),
        "control_mean_night_orders": c.mean(),
        "absolute_lift": diff,
        "relative_lift_pct": rel,
        "bootstrap_ci_low": ci_lo,
        "bootstrap_ci_high": ci_hi,
        "welch_p_value": welch.pvalue,
        "mann_whitney_p_value": mann.pvalue,
        "srm_p_value": chi.pvalue,
        "standard_error": se,
    }])
    readout.to_csv(REPORT / "experiment_readout.csv", index=False)
    balance.to_csv(REPORT / "balance_table.csv", index=False)
    secondary.to_csv(REPORT / "secondary_metrics.csv", index=False)
    arm.to_csv(PROCESSED / "experiment_user_mart.csv", index=False)

    # Unit economics summaries
    night = since[since["is_night"]]
    day = since[~since["is_night"]]
    store_cost = store_nights["night_store_cost"].sum()
    night_store_orders = len(night)
    allocation = store_cost / night_store_orders if night_store_orders else 0
    breakeven = allocation / 1 if False else 2300 / max(night["variable_cm"].mean(), 1e-9)
    summary = pd.DataFrame([{
        "night_orders": len(night),
        "night_variable_cm_per_order": night["variable_cm"].mean(),
        "night_full_cm_per_order": night["fully_loaded_cm"].mean(),
        "day_variable_cm_per_order": day["variable_cm"].mean(),
        "day_full_cm_per_order": day["fully_loaded_cm"].mean(),
        "allocated_store_cost_per_night_order": allocation,
        "night_store_cost_total": store_cost,
        "breakeven_night_orders_per_store_night": breakeven,
    }])
    summary.to_csv(REPORT / "unit_economics_summary.csv", index=False)

    # 4-week night-demand forecast: city-level seasonal naive (same week across 4-week history)
    night_by_city_week = (
        night.groupby(["city_canonical", "week_no"]).size().rename("night_orders").reset_index()
    )
    forecast_rows = []
    for city, g in night_by_city_week.groupby("city_canonical"):
        g = g.sort_values("week_no")
        train = g[g["week_no"] < g["week_no"].max()]
        if len(train) >= 8:
            back_actual = train.tail(4)["night_orders"].to_numpy()
            back_pred = train.iloc[-8:-4]["night_orders"].to_numpy()
            wape = np.abs(back_actual-back_pred).sum()/back_actual.sum() if back_actual.sum() else np.nan
        else:
            wape = np.nan
        recent = g.tail(4)["night_orders"].to_numpy()
        forecast = float(np.mean(recent))
        sd = float(np.std(recent, ddof=1)) if len(recent) > 1 else 0.0
        forecast_rows.append({
            "city": city, "forecast_next_week_night_orders": forecast,
            "lo95": max(0, forecast-1.96*sd),
            "hi95": forecast+1.96*sd,
            "backtest_wape_pct": None if np.isnan(wape) else wape*100,
        })
    pd.DataFrame(forecast_rows).to_csv(REPORT / "bonus_forecast.csv", index=False)

    # Spillover: naive and pre/post night-user vs non-night-user DiD proxy
    pre_launch = orders[~orders["is_since_launch"]].copy()
    night_users = set(night["customer_id"].unique())
    day_since = since[~since["is_night"]].groupby("customer_id").size()
    day_pre = pre_launch[~pre_launch["is_night"]].groupby("customer_id").size()
    spill = pd.DataFrame({
        "customer_id": list(set(day_since.index) | set(day_pre.index)),
    })
    spill["night_user"] = spill["customer_id"].isin(night_users)
    spill["post_day_orders"] = spill["customer_id"].map(day_since).fillna(0)
    spill["pre_day_orders"] = spill["customer_id"].map(day_pre).fillna(0)
    naive_gap = spill.loc[spill["night_user"], "post_day_orders"].mean() - spill.loc[~spill["night_user"], "post_day_orders"].mean()
    did = (
        (spill.loc[spill["night_user"], "post_day_orders"].mean()-spill.loc[spill["night_user"], "pre_day_orders"].mean())
        -(spill.loc[~spill["night_user"], "post_day_orders"].mean()-spill.loc[~spill["night_user"], "pre_day_orders"].mean())
    )
    pd.DataFrame([{"naive_gap_day_orders_per_user": naive_gap, "difference_in_differences": did}]).to_csv(REPORT / "bonus_spillover.csv", index=False)
    return readout


if __name__ == "__main__":
    print(run_analysis().to_string(index=False))
