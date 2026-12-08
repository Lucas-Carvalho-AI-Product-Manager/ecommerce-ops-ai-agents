"""Task-type agents: one prompt and one set of quality checks per kind of work.

Each agent turns a backlog task into a prompt, and validates the draft that
comes back against objective rules (length, required keyword, banned claims).
Those checks run before a human ever looks at the draft.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable

from .backlog import Task

BANNED_CLAIMS = ("melhor do mundo", "garantia vitalícia", "o mais barato", "100% garantido")

BASE_SYSTEM = (
    "Você é redator de e-commerce de uma loja brasileira de instrumentos e equipamentos de áudio. "
    "Escreva em português do Brasil, tom técnico e acessível, sem inventar especificações: "
    "use apenas os dados fornecidos. Nunca faça promessas absolutas de preço ou garantia."
)

Validator = Callable[[str, Task], list[str]]


def _has(text: str, term: str | None) -> bool:
    return not term or term.lower() in text.lower()


def _common_checks(text: str, task: Task) -> list[str]:
    issues = [f"contains banned claim: '{c}'" for c in BANNED_CLAIMS if c in text.lower()]
    if not text.strip():
        issues.append("empty output")
    return issues


def check_description(text: str, task: Task) -> list[str]:
    issues = _common_checks(text, task)
    words = len(text.split())
    if not 60 <= words <= 220:
        issues.append(f"length {words} words (expected 60-220)")
    if not _has(text, task.inputs.get("product_name")):
        issues.append("product name missing")
    if not _has(text, task.inputs.get("keyword")):
        issues.append("SEO keyword missing")
    return issues


def check_seo_meta(text: str, task: Task) -> list[str]:
    issues = _common_checks(text, task)
    title = re.search(r"^TITLE:\s*(.+)$", text, re.MULTILINE)
    desc = re.search(r"^DESCRIPTION:\s*(.+)$", text, re.MULTILINE)
    if not title or not desc:
        return issues + ["expected 'TITLE:' and 'DESCRIPTION:' lines"]
    t, d = title.group(1).strip(), desc.group(1).strip()
    if len(t) > 60:
        issues.append(f"title has {len(t)} chars (max 60)")
    if not 120 <= len(d) <= 160:
        issues.append(f"description has {len(d)} chars (expected 120-160)")
    if not _has(t, task.inputs.get("keyword")):
        issues.append("keyword missing from title")
    return issues


def check_alt_text(text: str, task: Task) -> list[str]:
    issues = _common_checks(text, task)
    if len(text) > 125:
        issues.append(f"alt text has {len(text)} chars (max 125)")
    if text.lower().startswith(("imagem de", "foto de")):
        issues.append("should not start with 'imagem de' / 'foto de'")
    if not _has(text, task.inputs.get("product_name")):
        issues.append("product name missing")
    return issues


def check_faq(text: str, task: Task) -> list[str]:
    issues = _common_checks(text, task)
    questions = len(re.findall(r"^P:", text, re.MULTILINE))
    answers = len(re.findall(r"^R:", text, re.MULTILINE))
    if questions < 3:
        issues.append(f"{questions} questions (expected at least 3)")
    if questions != answers:
        issues.append("every 'P:' needs an 'R:'")
    return issues


@dataclass(frozen=True)
class TaskAgent:
    task_type: str
    instruction: str
    validate: Validator

    def build_prompt(self, task: Task, feedback: list[str] | None = None) -> str:
        parts = [
            f"TYPE: {self.task_type}",
            f"TASK: {task.title}",
            f"INSTRUCTION: {self.instruction}",
            f"INPUT: {json.dumps(task.inputs, ensure_ascii=False)}",
        ]
        if task.acceptance_criteria:
            parts.append("ACCEPTANCE CRITERIA: " + "; ".join(task.acceptance_criteria))
        if feedback:
            parts.append("FIX THESE ISSUES FROM YOUR PREVIOUS DRAFT: " + "; ".join(feedback))
        return "\n".join(parts)


AGENTS: dict[str, TaskAgent] = {
    a.task_type: a
    for a in [
        TaskAgent(
            "product_description",
            "Escreva uma descrição de produto de 80 a 180 palavras, citando o nome do produto e a palavra-chave.",
            check_description,
        ),
        TaskAgent(
            "seo_meta",
            "Responda em duas linhas: 'TITLE: ...' (até 60 caracteres, com a palavra-chave) e "
            "'DESCRIPTION: ...' (120 a 160 caracteres).",
            check_seo_meta,
        ),
        TaskAgent(
            "image_alt_text",
            "Escreva um texto alternativo de até 125 caracteres descrevendo a imagem do produto, citando o nome.",
            check_alt_text,
        ),
        TaskAgent(
            "faq",
            "Escreva 3 a 5 perguntas frequentes com respostas curtas, no formato 'P: ...' e 'R: ...'.",
            check_faq,
        ),
    ]
}
