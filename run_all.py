import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.pipeline import run_pipeline
from src.analysis import run_analysis
from src.reporting import generate_dashboard_data, generate_pdf, generate_memo_pdf

if __name__ == "__main__":
    answers = run_pipeline()
    run_analysis()
    generate_dashboard_data()
    generate_pdf()
    generate_memo_pdf()
    print("Generated 12 answers:")
    print(answers.to_string(index=False))
