"""Backlog loading and prioritization.

The backlog is a CSV exported from the store's management spreadsheet:
one row per task, with sprint, priority, KPI and acceptance criteria.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

PRIORITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
REQUIRED_COLUMNS = {"task_id", "title", "type", "sprint", "priority"}


@dataclass
class Task:
    task_id: str
    title: str
    task_type: str
    sprint: int
    priority: str
    kpi: str = ""
    acceptance_criteria: list[str] = field(default_factory=list)
    inputs: dict[str, str] = field(default_factory=dict)

    @property
    def sort_key(self) -> tuple[int, int, str]:
        return (self.sprint, PRIORITY_ORDER.get(self.priority, 9), self.task_id)


def load_backlog(path: str | Path) -> list[Task]:
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Backlog is missing columns: {sorted(missing)}")
        tasks = []
        for row in reader:
            tasks.append(
                Task(
                    task_id=row["task_id"].strip(),
                    title=row["title"].strip(),
                    task_type=row["type"].strip(),
                    sprint=int(row["sprint"]),
                    priority=row["priority"].strip().upper(),
                    kpi=row.get("kpi", "").strip(),
                    acceptance_criteria=[c.strip() for c in row.get("acceptance_criteria", "").split(";") if c.strip()],
                    inputs={
                        k: v.strip()
                        for k in ("product_name", "brand", "category", "specs", "keyword")
                        if (v := row.get(k)) and v.strip()
                    },
                )
            )
    return tasks


def prioritize(tasks: list[Task], sprint: int | None = None) -> list[Task]:
    selected = [t for t in tasks if sprint is None or t.sprint == sprint]
    return sorted(selected, key=lambda t: t.sort_key)
