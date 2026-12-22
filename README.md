# Zippto Night Owl

## Live dashboard

- Vercel production: https://zippto-night-a24fjyotn-luckyjunghare032gmailcoms-projects.vercel.app
- Temporary Cloudflare tunnel: https://weekly-shop-perry-cat.trycloudflare.com

Timed hiring case study analyzing whether late-night orders create or destroy contribution margin.

## Run

```bash
python3.11 -m pip install -r requirements.txt
python3.11 run_all.py
python3.11 -m streamlit run dashboard/app.py
```

The first complete run populates the processed marts, 12-answer table, report, and dashboard data.

## 12 answers

See [report/answers.csv](report/answers.csv). Answers include cleaning, net GMV, night share, AOV, on-time %, contribution margin, repeat/refund rates, duplicates, UTC rows, and experiment lift.
