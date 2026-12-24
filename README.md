# Zippto Night Owl

## Live dashboard

- Vercel production: https://zippto-night-owl-orcin.vercel.app

Timed hiring case study analyzing whether late-night orders create or destroy contribution margin.

The public dashboard includes interactive weekly GMV, a city contribution-margin pie chart, delivery reliability, and experiment confidence-interval charts. Use the city, hour-band, and week filters to explore the results, switch between light and dark themes, or open the 12-answer audit trail from the left navigation.

## Run

```bash
python3.11 -m pip install -r requirements.txt
python3.11 run_all.py
python3.11 -m streamlit run dashboard/app.py
```

The first complete run populates the processed marts, 12-answer table, reports, and `public/data.json` used by the live dashboard.

## 12 answers

See [report/answers.csv](report/answers.csv). Answers include cleaning, net GMV, night share, AOV, on-time %, contribution margin, repeat/refund rates, duplicates, UTC rows, and experiment lift.