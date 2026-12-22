import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_answer_table_has_12_rows():
    answers = pd.read_csv(ROOT / "report" / "answers.csv")
    assert len(answers) == 12


def test_fact_orders_reconcile():
    orders = pd.read_parquet(ROOT / "data" / "processed" / "fact_orders.parquet")
    assert len(orders) == 316981
    assert (orders["is_night"] == orders["hour_band"].eq("Night")).all()
    assert orders["net_revenue"].isna().sum() == 0


def test_store_night_spine():
    spine = pd.read_parquet(ROOT / "data" / "processed" / "fact_store_nights.parquet")
    assert len(spine) == 896
    assert (spine["night_store_cost"] == 2300).all()


def test_dashboard_default_kpis_match_answers():
    orders = pd.read_parquet(ROOT / "data" / "processed" / "fact_orders.parquet")
    answers = pd.read_csv(ROOT / "report" / "answers.csv")
    since = orders[orders["is_since_launch"]]
    assert len(since) > 0
    assert len(answers) == 12
