"""Run 3-variant evaluation on the 37 sample development requests."""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from adpulse.creative.inspector import VisualInspector
from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.llm.client import LLMClient, UsageTracker
from adpulse.planner.decision_planner import DecisionPlanner
from adpulse.planner.serializer import serialize_plans_to_csv
from evaluation.evaluator import evaluate_csv_file, write_evaluation_markdown
from evaluation.usage_reporter import write_usage_report


def run_sample_comparison(dataset_dir: Path, eval_dir: Path) -> None:
    reqs = load_requests(dataset_dir / "sample_marketing_requests.csv")
    builder = EvidenceBundleBuilder(
        SQLiteRepository(dataset_dir),
        BriefRepository(dataset_dir / "campaign_briefs"),
    )
    bundles = [builder.build(r) for r in reqs]

    hybrid_tracker = UsageTracker()
    variants = [
        ("deterministic_rules", DecisionPlanner(LLMClient(enable_llm=False), dataset_dir=None)),
        ("llm_assisted_planner", DecisionPlanner(LLMClient(enable_llm=True), dataset_dir=None)),
        (
            "hybrid_visual_experiment",
            DecisionPlanner(
                LLMClient(enable_llm=True, tracker=hybrid_tracker),
                dataset_dir=dataset_dir,
                inspector=VisualInspector(cache_dir=eval_dir / ".visual_cache"),
            ),
        ),
    ]

    summary_rows = []
    for name, planner in variants:
        t0 = time.perf_counter()
        if name == "deterministic_rules":
            plans = [planner.plan(b, creative_recommendations=[], comparisons=[]) for b in bundles]
        elif name == "llm_assisted_planner":
            plans = [planner.plan(b, creative_recommendations=[], comparisons=[]) for b in bundles]
        else:
            plans = [planner.plan(b) for b in bundles]
        elapsed = round(time.perf_counter() - t0, 3)

        out_csv = eval_dir / f"sample_{name}.csv"
        serialize_plans_to_csv(plans, out_csv)
        evals = evaluate_csv_file(dataset_dir / "sample_marketing_requests.csv", out_csv, dataset_dir)
        passed = sum(1 for e in evals if e.verdict == "PASS")
        with_creative = sum(1 for p in plans if p.creative_recommendations)
        with_comp = sum(1 for p in plans if p.comparisons)
        summary_rows.append(
            {
                "variant": name,
                "total": len(evals),
                "passed": passed,
                "failed": len(evals) - passed,
                "with_creative_recs": with_creative,
                "with_comparisons": with_comp,
                "elapsed_sec": elapsed,
            }
        )
        if name == "hybrid_visual_experiment":
            write_evaluation_markdown(evals, eval_dir / "evaluation_sample.md")

    results_csv = eval_dir / "results_sample.csv"
    with results_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["variant", "total", "passed", "failed", "with_creative_recs", "with_comparisons", "elapsed_sec"],
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(summary_rows)

    failure_md = eval_dir / "failure_analysis.md"
    lines = [
        "# Sample 37-Case Variant Comparison & Failure Analysis",
        "",
        "| Variant | Total | Passed | Failed | With Creative Recs | With Comparisons | Elapsed (s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in summary_rows:
        lines.append(
            f"| {r['variant']} | {r['total']} | {r['passed']} | {r['failed']} | "
            f"{r['with_creative_recs']} | {r['with_comparisons']} | {r['elapsed_sec']} |"
        )
    failure_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_usage_report(hybrid_tracker, len(reqs), eval_dir / "usage_report_sample.md", run_label="Sample 37")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    run_sample_comparison(root / "dataset", Path(__file__).resolve().parent)
    print("Completed 3-variant sample evaluation.")
