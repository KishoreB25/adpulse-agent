"""CLI entry point for independent CSV evaluation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from evaluation.evaluator import evaluate_csv_file, write_evaluation_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate AdPulse output.csv")
    parser.add_argument("--requests", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--dataset-dir", type=Path, default=Path(__file__).resolve().parents[2] / "dataset")
    parser.add_argument("--report-md", type=Path, default=Path(__file__).resolve().parent / "evaluation.md")
    args = parser.parse_args()

    results = evaluate_csv_file(args.requests, args.output_csv, args.dataset_dir)
    write_evaluation_markdown(results, args.report_md)
    failed = sum(1 for r in results if r.verdict == "FAIL")
    print(f"Evaluated {len(results)} cases: {len(results) - failed} PASS, {failed} FAIL -> {args.report_md}")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
