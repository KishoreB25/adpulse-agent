"""Token usage and cost report generator for evaluation/usage_report.md."""

from __future__ import annotations

from pathlib import Path

from adpulse.llm.client import UsageTracker


def write_usage_report(
    tracker: UsageTracker,
    num_requests: int,
    out_path: Path,
    run_label: str = "Full Run",
) -> None:
    """Write evaluation/usage_report.md matching problem_statement.md requirements."""
    denom = max(1, num_requests)
    avg_tokens = tracker.total_tokens / denom
    avg_cost = tracker.total_cost_usd / denom

    lines = [
        f"# Token Usage and Cost Report ({run_label})",
        "",
        f"- **Requests in run:** {num_requests}",
        f"- **Total model calls:** {tracker.total_calls}",
        f"- **Total input tokens:** {tracker.total_input_tokens}",
        f"- **Total output tokens:** {tracker.total_output_tokens}",
        f"- **Total tokens:** {tracker.total_tokens}",
        f"- **Average tokens per request:** {avg_tokens:.2f}",
        f"- **Estimated total cost (USD):** ${tracker.total_cost_usd:.6f}",
        f"- **Estimated cost per request (USD):** ${avg_cost:.6f}",
        "",
        "## Per-Model Breakdown",
        "",
        "| Provider | Model | Calls | Input Tokens | Output Tokens | Total Tokens | Estimated Cost (USD) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    if tracker.by_model:
        for u in tracker.by_model.values():
            lines.append(
                f"| {u.provider} | {u.model} | {u.calls} | {u.input_tokens} | "
                f"{u.output_tokens} | {u.input_tokens + u.output_tokens} | ${u.estimated_cost_usd:.6f} |"
            )
    else:
        lines.append("| none (deterministic fallback) | deterministic-fallback | 0 | 0 | 0 | 0 | $0.000000 |")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
