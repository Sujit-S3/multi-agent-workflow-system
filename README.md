<div align="center">

# 🤖 Multi-Agent Workflow System

**Dependency graph · deterministic local workers · bounded retries · execution report — 9 tests passing, fully offline**

![Python](https://img.shields.io/badge/Python-111827?style=for-the-badge) ![Multi-Agent](https://img.shields.io/badge/Multi-Agent-111827?style=for-the-badge) ![Local workflow](https://img.shields.io/badge/Local%20workflow-111827?style=for-the-badge) ![9 tests](https://img.shields.io/badge/9%20tests-111827?style=for-the-badge)

</div>

---

# Multi-Agent Workflow System

A standalone Python workflow engine that coordinates deterministic local workers over a dependency graph. It executes actual text-processing functions, not language models or simulated provider responses. No credentials, third-party packages, shell execution, or network access are needed.

## Run

Requires Python 3.11 or newer.

```sh
python workflow.py example.json
python -m unittest discover -s tests -v
```

The CLI emits a JSON report containing the overall status, deterministic execution order, per-task outputs, attempts, and blocked dependencies. Exit status: 0 success, 1 task failure, 2 invalid workflow. A review's `accepted` field is a content assessment; a completed review itself counts as an executed task, even if content was rejected.

## Workflow format

A JSON object containing a `tasks` array. Each task requires a unique `id` and an allowlisted `role`. Optional `text` (input string), `depends_on` (array of task IDs) and `retries` (0–3 additional attempts) define data flow. See [example.json](example.json) for an out-of-order graph. The runner checks the entire graph for invalid references, duplicate IDs, cycles and unsupported roles before invoking any worker.

| Role | Real operation |
| --- | --- |
| `plan` | Converts supplied nonempty input lines into numbered-workflow-ready steps. |
| `analyze` | Counts words and returns frequency-ranked terms from supplied text, or upstream plan steps if text is empty. |
| `review` | Checks upstream outputs for missing or empty work and reports findings. |

The scheduler selects the first ready task in input order, passes only dependency outputs, records failed attempts, skips descendants of exhausted failures, and continues unrelated tasks. Trusted Python callers can supply an explicit worker registry for extension; JSON cannot import code, run commands, or register workers. Reports omit raw exception details. Input is bounded to 1 MB, 100 tasks, and 20,000 characters per task.

## Limitations

This is a sequential, in-process local orchestrator: no concurrent execution, durable queues, autonomous LLM reasoning, external integrations, or human authorization system. Custom Python worker implementations are trusted code, not sandboxed. The built-in retry behavior is demonstrated through injected test workers; the built-in deterministic roles generally do not fail transiently. Do not put confidential text into reports intended for publication.

CI runs on Python 3.11 and 3.12 without provider calls.


## Next things I want to try

- a persistent run-history page and a real human-approval/checkpoint mechanism as future work
- one more worker agent example

## Verified offline walkthrough

This image is a formatted capture of actual local command output. At this revision, **9 tests pass**. Running the example prints a genuine dependency-safe execution order: plan, analyze, review. Roles are deterministic local text functions. No LLM agents, human authorization, durable checkpoints, SQLite database or hosted scheduler are implemented in this core.

![Actual workflow execution report with dependency-safe task order](docs/media/execution-order.jpg)
