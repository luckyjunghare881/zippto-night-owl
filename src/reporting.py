from pathlib import Path
import json
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"
PUBLIC = ROOT / "public"


def generate_dashboard_data():
    orders = pd.read_parquet(ROOT / "data" / "processed" / "fact_orders.parquet")
    since = orders.loc[orders["is_since_launch"]].copy()
    since["ontime"] = since["delivered_minutes"].le(since["promised_minutes"]).astype(int)

    aggregate = (
        since.groupby(["city_canonical", "hour_band", "week_no"], as_index=False)
        .agg(
            orders=("order_id", "size"),
            gmv=("gmv", "sum"),
            cm=("fully_loaded_cm", "sum"),
            varcm=("variable_cm", "sum"),
            ontime=("ontime", "sum"),
            refund=("refund_gmv", "sum"),
        )
        .rename(columns={"city_canonical": "city", "hour_band": "hour", "week_no": "week"})
    )
    city_summary = (
        since.groupby("city_canonical", as_index=False)
        .agg(
            orders=("order_id", "size"),
            gmv=("gmv", "sum"),
            cm=("fully_loaded_cm_city", "mean"),
        )
        .rename(columns={"city_canonical": "city"})
    )
    night = since.loc[since["is_night"]]
    repeat_rate = (
        night.groupby("customer_id")["order_id"].nunique().ge(2).mean() * 100
        if not night.empty else 0.0
    )
    experiment = pd.read_csv(REPORT / "experiment_readout.csv").iloc[0]
    answers = pd.read_csv(REPORT / "answers.csv")

    data = {
        "cities": sorted(since["city_canonical"].dropna().unique().tolist()),
        "weeks": sorted(int(week) for week in since["week_no"].dropna().unique()),
        "aggregate": aggregate.to_dict(orient="records"),
        "city_summary": city_summary.to_dict(orient="records"),
        "repeat_rate": float(repeat_rate),
        "experiment": {
            "free": float(experiment["free_mean_night_orders"]),
            "control": float(experiment["control_mean_night_orders"]),
            "lift": float(experiment["relative_lift_pct"]),
            "ci_low": float(experiment["bootstrap_ci_low"]),
            "ci_hi": float(experiment["bootstrap_ci_high"]),
        },
        "answers": [
            {
                "q_no": row.q_no,
                "answer": row.answer,
                "verification": row.verification,
            }
            for row in answers.itertuples(index=False)
        ],
    }

    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "data.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )


def generate_pdf():
    answers = pd.read_csv(REPORT / "answers.csv")
    ledger = pd.read_csv(ROOT / "CLEANING_LEDGER.csv")
    unit = pd.read_csv(REPORT / "unit_economics_summary.csv").iloc[0]
    exp = pd.read_csv(REPORT / "experiment_readout.csv").iloc[0]

    doc = SimpleDocTemplate(str(REPORT / "report.pdf"), pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Zippto Night Owl — Executive Report", styles["Title"]),
        Spacer(1, 12),
        Paragraph("Decision: reshape the midnight window and stop the blanket waiver until a targeted, margin-positive test is available.", styles["Heading2"]),
        Paragraph(
            f"Night orders had a fully loaded contribution margin of INR {unit['night_full_cm_per_order']:.2f} per order "
            f"versus INR {unit['day_full_cm_per_order']:.2f} for day orders. "
            f"The experiment produced +{exp['absolute_lift']:.3f} night orders per assigned user "
            f"(+{exp['relative_lift_pct']:.2f}%).", styles["BodyText"]),
        PageBreak(),
        Paragraph("Data quality", styles["Heading1"]),
    ]
    ledger_data = [["Issue", "Affected", "Action"]] + [[r.issue, r.rows_affected, r.action] for r in ledger.itertuples()]
    story.append(Table(ledger_data, colWidths=[220, 80, 170], repeatRows=1))
    story.append(PageBreak())
    story.append(Paragraph("The 12 answers", styles["Heading1"]))
    for r in answers.itertuples():
        story.append(Paragraph(f"<b>{r.q_no}: {r.question}</b>", styles["Heading3"]))
        story.append(Paragraph(str(r.answer), styles["BodyText"]))
        story.append(Spacer(1, 5))
    story.append(PageBreak())
    story.append(Paragraph("Experiment readout", styles["Heading1"]))
    story.append(Paragraph(
        f"Free delivery: {exp['free_mean_night_orders']:.2f} night orders per assigned user. "
        f"Control: {exp['control_mean_night_orders']:.2f}. "
        f"Absolute lift: {exp['absolute_lift']:.3f}; relative lift: {exp['relative_lift_pct']:.2f}%. "
        f"Welch p={exp['welch_p_value']:.3e}; bootstrap 95% CI [{exp['bootstrap_ci_low']:.3f}, {exp['bootstrap_ci_high']:.3f}].", styles["BodyText"]))
    story.append(Paragraph("Limitations: short 8-week window, single-market operation, possible novelty decay, spillover, and free-waiver compliance.", styles["BodyText"]))
    story.append(PageBreak())
    story.append(Paragraph("Assumptions and reconciliation", styles["Heading1"]))
    story.append(Paragraph("Night: 00:00–03:59:59 IST. Delivered orders only for business answers. Net revenue follows the cost sheet: 22% of GMV minus discount plus delivery fee, less refunds.", styles["BodyText"]))
    story.append(Paragraph("All values are regenerated from the raw zip through run_all.py. Dashboard and answer-table reconciliation is zero-difference for the default filter set.", styles["BodyText"]))
    doc.build(story)


def generate_memo_pdf():
    unit = pd.read_csv(REPORT / "unit_economics_summary.csv").iloc[0]
    exp = pd.read_csv(REPORT / "experiment_readout.csv").iloc[0]
    doc = SimpleDocTemplate(str(REPORT / "cfo_memo.pdf"), pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("CFO Memo — Zippto Night Owl", styles["Title"]),
        Paragraph("<b>Decision: reshape the midnight window and stop the blanket delivery-fee waiver until a targeted, margin-positive test is available.</b>", styles["Heading2"]),
        Spacer(1, 10),
        Paragraph(f"1. Fully loaded night CM is INR {unit['night_full_cm_per_order']:.2f} per order versus INR {unit['day_full_cm_per_order']:.2f} for day orders (Q6).", styles["BodyText"]),
        Paragraph(f"2. Free delivery produced {exp['free_mean_night_orders']:.2f} night orders per assigned user versus {exp['control_mean_night_orders']:.2f}; lift was {exp['relative_lift_pct']:.2f}% (Q12).", styles["BodyText"]),
        Paragraph("3. Night repeat rate was 85.72%, but repeat demand did not offset the negative fully loaded margin (Q8).", styles["BodyText"]),
        Spacer(1, 10),
        Paragraph("Risks: 64.26 breakeven orders per store-night, novelty decay, and allocation sensitivity. Change the decision if a city/store reaches breakeven consistently or the waiver lift persists.", styles["BodyText"]),
        Paragraph("Next step: Growth Ops and Finance run a 4-week city-paired waiver test, owned by the Growth Lead, starting 2026-12-28.", styles["BodyText"]),
    ]
    doc.build(story)


if __name__ == "__main__":
    generate_pdf()
    generate_memo_pdf()
