import csv
import tempfile
import unittest
from pathlib import Path

from backlog_agents.agents import check_alt_text, check_description, check_faq, check_seo_meta
from backlog_agents.backlog import Task, load_backlog, prioritize
from backlog_agents.cli import DEFAULT_BACKLOG
from backlog_agents.llm import MockLLM
from backlog_agents.runner import run_backlog, run_task, write_outputs


def task(task_type="seo_meta", **inputs):
    inputs = inputs or {"product_name": "Synth X", "keyword": "sintetizador"}
    return Task("T-1", "test", task_type, 1, "P1", inputs=inputs)


class ScriptedLLM:
    """Returns the given replies in order and records the prompts."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, system, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0)


class BrokenLLM:
    def complete(self, system, prompt):
        raise ConnectionError("API down")


GOOD_META = "TITLE: Sintetizador Synth X\nDESCRIPTION: " + "x" * 130


class BacklogTests(unittest.TestCase):
    def test_sample_backlog_loads(self):
        tasks = load_backlog(DEFAULT_BACKLOG)
        self.assertEqual(len(tasks), 8)
        self.assertEqual(tasks[0].inputs["keyword"], "sintetizador analógico")
        self.assertEqual(len(tasks[0].acceptance_criteria), 3)

    def test_prioritize_by_sprint_then_priority(self):
        tasks = prioritize(load_backlog(DEFAULT_BACKLOG))
        keys = [(t.sprint, t.priority) for t in tasks]
        self.assertEqual(keys, sorted(keys))

    def test_filter_by_sprint(self):
        self.assertTrue(all(t.sprint == 2 for t in prioritize(load_backlog(DEFAULT_BACKLOG), sprint=2)))

    def test_missing_columns_rejected(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("task_id,title\nT1,x\n")
        with self.assertRaises(ValueError):
            load_backlog(f.name)


class ValidatorTests(unittest.TestCase):
    def test_seo_meta_ok(self):
        self.assertEqual(check_seo_meta(GOOD_META, task()), [])

    def test_seo_meta_too_long_title(self):
        issues = check_seo_meta("TITLE: sintetizador " + "a" * 60 + "\nDESCRIPTION: " + "x" * 130, task())
        self.assertTrue(any("title has" in i for i in issues))

    def test_banned_claim_flagged(self):
        issues = check_alt_text("Synth X, o melhor do mundo", task("image_alt_text"))
        self.assertTrue(any("banned claim" in i for i in issues))

    def test_alt_text_prefix_flagged(self):
        self.assertTrue(check_alt_text("Imagem de Synth X", task("image_alt_text")))

    def test_description_needs_keyword(self):
        text = "Synth X " + "palavra " * 70
        self.assertIn("SEO keyword missing", check_description(text, task("product_description")))

    def test_faq_needs_three_pairs(self):
        self.assertTrue(check_faq("P: a?\nR: b", task("faq")))


class RunnerTests(unittest.TestCase):
    def test_unsupported_type_goes_to_manual(self):
        self.assertEqual(run_task(task("ux_fix"), MockLLM()).status, "manual")

    def test_self_correction_retry_with_feedback(self):
        llm = ScriptedLLM("TITLE: sem palavra\nDESCRIPTION: curta", GOOD_META)
        result = run_task(task(), llm)
        self.assertEqual(result.status, "ready_for_review")
        self.assertEqual(result.attempts, 2)
        self.assertIn("FIX THESE ISSUES", llm.prompts[1])

    def test_needs_rework_after_max_attempts(self):
        result = run_task(task(), ScriptedLLM("bad", "still bad"))
        self.assertEqual(result.status, "needs_rework")
        self.assertTrue(result.issues)

    def test_llm_error_is_captured(self):
        self.assertEqual(run_task(task(), BrokenLLM()).status, "error")

    def test_full_run_writes_review_queue(self):
        summary = run_backlog(prioritize(load_backlog(DEFAULT_BACKLOG)), MockLLM())
        self.assertEqual(summary.count("manual"), 1)
        with tempfile.TemporaryDirectory() as d:
            queue = write_outputs(summary, d)
            with open(queue, encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 8)
            self.assertTrue((Path(d) / "TASK-001.md").exists())


if __name__ == "__main__":
    unittest.main()
