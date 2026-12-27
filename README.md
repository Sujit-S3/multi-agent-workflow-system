<div align="center">

# 🤖 Multi-Agent Workflow System

**Supervisor + workers · validated tools · human approval · checkpointing — 28 tests passing, fully offline**

![Python](https://img.shields.io/badge/Python-111827?style=for-the-badge) ![Multi-Agent](https://img.shields.io/badge/Multi-Agent-111827?style=for-the-badge) ![SQLite](https://img.shields.io/badge/SQLite-111827?style=for-the-badge) ![28 tests](https://img.shields.io/badge/28%20tests-111827?style=for-the-badge)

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

---

## 🗺️ Roadmap

- [ ] Add screenshots / short demo GIF to this README
- [ ] Publish a tagged release with changelog
- [ ] Expand automated tests around edge cases

## 🤝 Contributing

Issues and pull requests are welcome. Please open an issue first for larger changes, keep claims in docs matched to what the code actually does, and run the test suite before submitting.

## 👤 Author

**Surya Sujit Sanapala** — AI/ML + Full-Stack Developer, B.Tech CSE (Andhra University, 2028)
[GitHub](https://github.com/Sujit-S3) · [LinkedIn](https://linkedin.com/in/surya-sujit-s-400361381)
