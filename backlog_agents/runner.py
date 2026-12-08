"""Runs backlog tasks through their agents and builds a human review queue.

Flow per task: draft -> automatic checks -> one self-correction retry with
the issues as feedback -> `ready_for_review` or `needs_rework`.
Tasks with no agent (e.g. UX fixes) are routed to `manual`.
Nothing is published automatically: a person approves every draft.
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from pathlib import Path

from .agents import AGENTS, BASE_SYSTEM
from .backlog import Task
from .llm import LLM

log = logging.getLogger(__name__)


@dataclass
class TaskResult:
    task: Task
    status: str  # ready_for_review | needs_rework | manual | error
    draft: str = ""
    issues: list[str] = field(default_factory=list)
    attempts: int = 0


@dataclass
class RunSummary:
    results: list[TaskResult]

    def count(self, status: str) -> int:
        return sum(r.status == status for r in self.results)

    @property
    def automated(self) -> int:
        return sum(r.status in ("ready_for_review", "needs_rework") for r in self.results)

    @property
    def first_pass_rate(self) -> float:
        auto = [r for r in self.results if r.status in ("ready_for_review", "needs_rework")]
        if not auto:
            return 0.0
        return sum(r.status == "ready_for_review" and r.attempts == 1 for r in auto) / len(auto)


def run_task(task: Task, llm: LLM, max_attempts: int = 2) -> TaskResult:
    agent = AGENTS.get(task.task_type)
    if agent is None:
        return TaskResult(task, "manual", issues=[f"no agent for type '{task.task_type}'"])
    feedback: list[str] | None = None
    draft, issues = "", []
    for attempt in range(1, max_attempts + 1):
        try:
            draft = llm.complete(BASE_SYSTEM, agent.build_prompt(task, feedback)).strip()
        except Exception as exc:
            log.warning("LLM failed on %s: %s", task.task_id, exc)
            return TaskResult(task, "error", issues=[str(exc)], attempts=attempt)
        issues = agent.validate(draft, task)
        if not issues:
            return TaskResult(task, "ready_for_review", draft, [], attempt)
        feedback = issues
    return TaskResult(task, "needs_rework", draft, issues, max_attempts)


def run_backlog(tasks: list[Task], llm: LLM) -> RunSummary:
    return RunSummary([run_task(t, llm) for t in tasks])


def write_outputs(summary: RunSummary, out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for r in summary.results:
        t = r.task
        lines = [
            f"# {t.task_id}: {t.title}",
            "",
            f"- **Status:** {r.status}",
            f"- **Type:** {t.task_type} | **Sprint:** {t.sprint} | **Priority:** {t.priority}",
            f"- **KPI:** {t.kpi or '-'}",
            "",
            "## Draft",
            "",
            r.draft or "_(no draft)_",
            "",
            "## Automatic checks",
            "",
            *([f"- ⚠️ {i}" for i in r.issues] or ["- ✅ all checks passed"]),
            "",
            "## Human approval",
            "",
            *[f"- [ ] {c}" for c in t.acceptance_criteria],
            "- [ ] Approved for publishing",
            "- [ ] Before/after evidence recorded",
        ]
        (out / f"{t.task_id}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    queue = out / "review_queue.csv"
    with open(queue, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "title", "type", "sprint", "priority", "status", "attempts", "issues"])
        for r in summary.results:
            t = r.task
            w.writerow([t.task_id, t.title, t.task_type, t.sprint, t.priority, r.status, r.attempts, " | ".join(r.issues)])
    return queue
