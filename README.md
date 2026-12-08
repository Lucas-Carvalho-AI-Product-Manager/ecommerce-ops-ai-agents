# AI Agents for an E-commerce Operational Backlog

> Prototype built to help run the operational backlog of a music gear e-commerce store: 69 tasks organized in 6 sprints, each with priority, KPI and acceptance criteria.
> The products in `data/sample_backlog.csv` are fictional sample data.

## The problem

A small e-commerce team has a long list of high-impact but repetitive work: product descriptions, SEO meta tags, image alt text, FAQs. Each task is simple, but there are dozens of them, and they compete with daily operations. The backlog was well organized (sprints, priorities, KPIs, acceptance criteria), but **execution capacity** was the bottleneck.

**Goal:** let AI agents produce first drafts at scale, while keeping quality and a human approval step.

## How it works

```mermaid
flowchart LR
    A[Backlog CSV<br/>sprint, priority, KPI,<br/>acceptance criteria] --> B[Prioritize<br/>sprint then P0-P3]
    B --> C{Agent for<br/>this task type?}
    C -- no --> M[manual<br/>e.g. UX fixes]
    C -- yes --> D[Agent drafts]
    D --> E[Automatic checks<br/>length, keyword,<br/>banned claims]
    E -- issues --> F[Self-correction<br/>retry with feedback]
    F --> E
    E -- pass --> G[ready_for_review]
    E -- still failing --> H[needs_rework]
    G --> I[(Review queue<br/>+ one file per task)]
    H --> I
    M --> I
```

| Agent | Output | Automatic checks |
|---|---|---|
| `product_description` | 80–180 word description | 60–220 words, product name, SEO keyword |
| `seo_meta` | Title + meta description | Title ≤ 60 chars with keyword, description 120–160 chars |
| `image_alt_text` | Image alt text | ≤ 125 chars, product name, no "imagem de…" |
| `faq` | FAQ in `P:` / `R:` format | at least 3 Q&A pairs |

All agents also block **banned claims** ("melhor do mundo", "garantia vitalícia"…) and are told never to invent specs.

## Product decisions

| Decision | Why |
|---|---|
| **One agent per task type** | Focused prompts and objective checks beat one generic "do the task" agent. |
| **Checks before human review** | People only spend time on drafts that already meet the objective rules. |
| **One self-correction retry** | Most failures are fixable formatting issues. A second try with explicit feedback is cheap; a third rarely helps. |
| **Unsupported tasks go to `manual`** | The agents don't pretend to fix UX bugs. The queue still tracks them, so the whole backlog stays visible. |
| **Nothing is published automatically** | Each task file has a human approval checklist built from the task's own acceptance criteria, plus a before/after evidence check. |

## Quick start

Requires Python 3.10+.

```bash
# Offline demo with the mock LLM
python -m backlog_agents.cli --mock
python -m backlog_agents.cli --mock --sprint 1

# With Claude
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key
python -m backlog_agents.cli --backlog path/to/your_backlog.csv --out outputs
```

Sample output:

```
TASK-001  P0 S1  ready_for_review  Reescrever descrição do sintetizador MS-1
TASK-002  P0 S1  ready_for_review  Meta title e description da página do MS-1
TASK-005  P0 S1  manual            Corrigir botão de compra cortado no mobile
...
8 tasks | ready: 7 | rework: 0 | manual: 1 | errors: 0 | first-pass rate: 100%
```

That output comes from the deterministic mock, not from a real model run.

### Backlog format

| Column | Required | Example |
|---|---|---|
| `task_id`, `title`, `type`, `sprint`, `priority` | yes | `TASK-001`, …, `seo_meta`, `1`, `P0` |
| `kpi` | no | `CTR orgânico` |
| `acceptance_criteria` | no | `Título até 60 caracteres;Descrição entre 120 e 160` |
| `product_name`, `brand`, `category`, `specs`, `keyword` | no | agent inputs; `specs` separated by `;` |

## Tests

```bash
python -m unittest discover -s tests -t .
```

There are 15 tests. They cover backlog loading and prioritization, every validator, the self-correction retry, the manual routing, LLM error handling and the review queue output.

## Metrics to track

These are targets, not measured results.

| Metric | Why it matters |
|---|---|
| Tasks completed per sprint, before vs. after agents | Throughput, the core value |
| First-pass rate (drafts that pass checks on the first try) | Prompt quality |
| Human edit rate before approval | Real quality and trust |
| Task KPIs (product page conversion, organic CTR) | Business impact |

## Next steps

- Publish approved content to the store through its API
- More agents: category pages, email campaigns, product comparison tables
- Learn from human edits to improve prompts

## Project structure

```
backlog_agents/
  backlog.py  # CSV loading, validation, prioritization
  agents.py   # task-type agents: prompts + quality checks
  runner.py   # draft -> check -> retry -> review queue
  llm.py      # Claude client + offline mock
  cli.py
data/sample_backlog.csv
tests/
```

---
Built by [Lucas Carvalho](https://www.linkedin.com/in/lucas-carvalho888), Data PM moving into AI Product Management.
