"""AdPulse Agent CLI entry point for generating output.csv, evaluation.md, and usage_report.md."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from adpulse.creative.inspector import VisualInspector
from adpulse.data.brief_loader import BriefRepository
from adpulse.data.csv_loader import load_requests
from adpulse.data.evidence_builder import EvidenceBundleBuilder
from adpulse.data.sqlite_repo import SQLiteRepository
from adpulse.llm.client import LLMClient, UsageTracker, load_env_if_present
from adpulse.logging_utils import get_logger
from adpulse.planner.decision_planner import DecisionPlan, DecisionPlanner
from adpulse.planner.serializer import serialize_plans_to_csv
from evaluation.evaluator import evaluate_csv_file, write_evaluation_markdown
from evaluation.usage_reporter import write_usage_report

logger = get_logger(__name__)


def _config_hash(args: argparse.Namespace, model_routes: list[tuple[str, str]]) -> str:
    payload = json.dumps(
        {
            "requests": str(args.requests.resolve()),
            "enable_llm": bool(args.enable_llm),
            "routes": model_routes,
            "prompt_version": "v1",
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _load_checkpoint(ckpt_path: Path, cfg_hash: str) -> dict[str, DecisionPlan]:
    if not ckpt_path.exists():
        return {}
    cached: dict[str, DecisionPlan] = {}
    with ckpt_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("config_hash") != cfg_hash:
                continue
            p = rec["plan"]
            cached[p["case_id"]] = DecisionPlan(**p)
    return cached


def _append_checkpoint(ckpt_path: Path, cfg_hash: str, plan: DecisionPlan) -> None:
    ckpt_path.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "config_hash": cfg_hash,
        "plan": {
            "case_id": plan.case_id,
            "allocations": plan.allocations,
            "unallocated_budget_usd": plan.unallocated_budget_usd,
            "decision_metrics": plan.decision_metrics,
            "creative_recommendations": plan.creative_recommendations,
            "comparisons": plan.comparisons,
            "evidence_refs": plan.evidence_refs,
            "rationale": plan.rationale,
        },
    }
    with ckpt_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> int:
    repo_root = CODE_DIR.parent
    load_env_if_present(CODE_DIR / ".env")

    parser = argparse.ArgumentParser(description="Run AdPulse Agent on marketing requests.")
    parser.add_argument(
        "--requests",
        type=Path,
        default=repo_root / "dataset" / "marketing_requests.csv",
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=repo_root / "dataset",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=repo_root / "output.csv",
    )
    parser.add_argument(
        "--eval-dir",
        type=Path,
        default=CODE_DIR / "evaluation",
    )
    parser.add_argument(
        "--enable-llm",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Use configured cloud LLM for rationale/visual synthesis (default: True).",
    )
    parser.add_argument(
        "--timeout-sec",
        type=float,
        default=15.0,
    )
    parser.add_argument(
        "--resume",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Resume from checkpoint keyed by case_id and config hash.",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    tracker = UsageTracker()
    llm = LLMClient(enable_llm=args.enable_llm, tracker=tracker, timeout_sec=args.timeout_sec)
    inspector = VisualInspector(
        llm_client=llm,
        cache_dir=args.eval_dir / ".visual_cache",
        prompt_version="v1",
    )
    builder = EvidenceBundleBuilder(
        SQLiteRepository(args.dataset_dir),
        BriefRepository(args.dataset_dir / "campaign_briefs"),
    )
    planner = DecisionPlanner(llm_client=llm, dataset_dir=args.dataset_dir, inspector=inspector)

    requests = load_requests(args.requests)
    cfg_hash = _config_hash(args, llm.routes)
    ckpt_path = args.eval_dir / ".run_checkpoint.jsonl"
    cached = _load_checkpoint(ckpt_path, cfg_hash) if args.resume else {}

    plans: list[DecisionPlan] = []
    for idx, req in enumerate(requests, start=1):
        if req.case_id in cached:
            plans.append(cached[req.case_id])
        else:
            bundle = builder.build(req)
            plan = planner.plan(bundle)
            plans.append(plan)
            if args.resume:
                _append_checkpoint(ckpt_path, cfg_hash, plan)
        if idx % 50 == 0 or idx == len(requests):
            logger.info("Processed %d / %d requests (LLM calls=%d)", idx, len(requests), tracker.total_calls)

    serialize_plans_to_csv(plans, args.output_csv)
    evals = evaluate_csv_file(args.requests, args.output_csv, args.dataset_dir)
    write_evaluation_markdown(evals, args.eval_dir / "evaluation.md")
    write_usage_report(tracker, len(requests), args.eval_dir / "usage_report.md", run_label="Full Run")

    failed = sum(1 for e in evals if e.verdict == "FAIL")
    elapsed = round(time.perf_counter() - t0, 2)
    print(
        f"Completed {len(plans)} cases in {elapsed}s -> {args.output_csv} "
        f"(eval: {len(evals) - failed} PASS, {failed} FAIL; "
        f"LLM calls={tracker.total_calls}, tokens={tracker.total_tokens})"
    )
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
