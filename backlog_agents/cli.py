"""Command-line entry point.

    python -m backlog_agents.cli --sprint 1
    python -m backlog_agents.cli --backlog my_backlog.csv --out outputs --mock
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .backlog import load_backlog, prioritize
from .llm import get_llm
from .runner import run_backlog, write_outputs

DEFAULT_BACKLOG = Path(__file__).resolve().parent.parent / "data" / "sample_backlog.csv"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run e-commerce backlog tasks through AI agents (prototype)")
    parser.add_argument("--backlog", default=DEFAULT_BACKLOG)
    parser.add_argument("--sprint", type=int)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--out", default="outputs")
    parser.add_argument("--mock", action="store_true", help="use the offline mock LLM")
    args = parser.parse_args(argv)

    tasks = prioritize(load_backlog(args.backlog), sprint=args.sprint)[: args.limit]
    summary = run_backlog(tasks, get_llm(force_mock=args.mock))
    queue = write_outputs(summary, args.out)

    for r in summary.results:
        print(f"{r.task.task_id:<9} {r.task.priority} S{r.task.sprint}  {r.status:<17} {r.task.title}")
    print(
        f"\n{len(summary.results)} tasks | ready: {summary.count('ready_for_review')} | "
        f"rework: {summary.count('needs_rework')} | manual: {summary.count('manual')} | "
        f"errors: {summary.count('error')} | first-pass rate: {summary.first_pass_rate:.0%}"
    )
    print(f"Review queue: {queue}")


if __name__ == "__main__":
    main()
