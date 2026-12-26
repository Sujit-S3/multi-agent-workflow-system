"""A deterministic, offline workflow runner with fixed local worker roles."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from typing import Callable

MAX_TASKS = 100
MAX_TEXT = 20_000
MAX_RETRIES = 3
IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?")

class ValidationError(ValueError):
    pass

@dataclass(frozen=True)
class Task:
    task_id: str
    role: str
    text: str
    depends_on: tuple[str, ...]
    retries: int

Worker = Callable[[str, dict[str, dict]], dict]

def plan(text: str, dependencies: dict[str, dict]) -> dict:
    lines = [line.strip(" -\t") for line in text.splitlines() if line.strip(" -\t")]
    return {"steps": lines, "step_count": len(lines)}

def analyze(text: str, dependencies: dict[str, dict]) -> dict:
    if not text:
        text = " ".join(step for value in dependencies.values() for step in value.get("steps", []))
    words = WORD.findall(text.lower())
    counts = Counter(words)
    return {"word_count": len(words), "unique_words": len(counts),
            "top_words": sorted(counts.items(), key=lambda entry: (-entry[1], entry[0]))[:5]}

def review(text: str, dependencies: dict[str, dict]) -> dict:
    issues = []
    if not dependencies:
        issues.append("No upstream output supplied")
    for task_id, result in dependencies.items():
        if "word_count" in result and result["word_count"] == 0:
            issues.append(f"{task_id}: no words")
        if "step_count" in result and result["step_count"] == 0:
            issues.append(f"{task_id}: no steps")
    return {"accepted": not issues, "issues": issues, "checked": sorted(dependencies)}

BUILTINS: dict[str, Worker] = {"plan": plan, "analyze": analyze, "review": review}

def validate(spec: object, roles: set[str]) -> list[Task]:
    if not isinstance(spec, dict) or set(spec) != {"tasks"}:
        raise ValidationError("workflow must contain only a tasks array")
    raw = spec["tasks"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_TASKS:
        raise ValidationError(f"tasks must contain 1-{MAX_TASKS} entries")
    tasks = []
    ids = set()
    for item in raw:
        if not isinstance(item, dict) or not {"id", "role"} <= set(item) or set(item) - {"id", "role", "text", "depends_on", "retries"}:
            raise ValidationError("each task requires id and role; unexpected field")
        task_id, role = item["id"], item["role"]
        if not isinstance(task_id, str) or not IDENTIFIER.fullmatch(task_id) or task_id in ids:
            raise ValidationError("task ids must be unique alphanumeric identifiers")
        if not isinstance(role, str) or role not in roles:
            raise ValidationError(f"{task_id}: role is not allowlisted")
        text, deps, retries = item.get("text", ""), item.get("depends_on", []), item.get("retries", 0)
        if not isinstance(text, str) or len(text) > MAX_TEXT:
            raise ValidationError(f"{task_id}: text must be at most {MAX_TEXT} characters")
        if not isinstance(deps, list) or any(not isinstance(dep, str) for dep in deps) or len(set(deps)) != len(deps):
            raise ValidationError(f"{task_id}: dependencies must be unique strings")
        if type(retries) is not int or not 0 <= retries <= MAX_RETRIES:
            raise ValidationError(f"{task_id}: retries must be 0-{MAX_RETRIES}")
        ids.add(task_id)
        tasks.append(Task(task_id, role, text, tuple(deps), retries))
    for task in tasks:
        if task.task_id in task.depends_on or not set(task.depends_on) <= ids:
            raise ValidationError(f"{task.task_id}: invalid dependency")
    # Topological sorting validates all tasks before any execution.
    ordered, done = [], set()
    pending = list(tasks)
    while pending:
        ready = next((task for task in pending if set(task.depends_on) <= done), None)
        if ready is None:
            raise ValidationError("workflow contains a dependency cycle")
        ordered.append(ready)
        done.add(ready.task_id)
        pending.remove(ready)
    return ordered

def run(spec: object, workers: dict[str, Worker] | None = None) -> dict:
    # Custom worker registration is programmatic only, never loaded from JSON.
    workers = dict(BUILTINS if workers is None else workers)
    tasks = validate(spec, set(workers))
    evidence: dict[str, dict] = {}
    for task in tasks:
        blocked = [dep for dep in task.depends_on if evidence[dep]["status"] != "succeeded"]
        entry = {"id": task.task_id, "role": task.role, "depends_on": list(task.depends_on), "attempts": []}
        if blocked:
            entry.update(status="skipped", blocked_by=blocked)
        else:
            # Deep copies protect upstream evidence from accidental worker mutation.
            inputs = {dep: evidence[dep]["output"] for dep in task.depends_on}
            for attempt in range(1, task.retries + 2):
                try:
                    output = workers[task.role](task.text, json.loads(json.dumps(inputs)))
                    if not isinstance(output, dict):
                        raise TypeError("workers must return dictionaries")
                    output = json.loads(json.dumps(output, allow_nan=False))
                except Exception as exc:
                    # Public reports intentionally avoid potentially sensitive exception details.
                    entry["attempts"].append({"number": attempt, "status": "failed", "error_type": type(exc).__name__})
                else:
                    entry["attempts"].append({"number": attempt, "status": "succeeded"})
                    entry.update(status="succeeded", output=output)
                    break
            else:
                entry["status"] = "failed"
        evidence[task.task_id] = entry
    return {"status": "succeeded" if all(e["status"] == "succeeded" for e in evidence.values()) else "failed",
            "execution_order": list(evidence), "tasks": list(evidence.values())}

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", type=Path, help="local JSON workflow file")
    args = parser.parse_args(argv)
    try:
        # Limit input size before parsing untrusted JSON.
        with args.workflow.open("rb") as source:
            raw = source.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValidationError("workflow file exceeds 1 MB")
        report = run(json.loads(raw))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(json.dumps({"status": "invalid", "error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "succeeded" else 1

if __name__ == "__main__":
    sys.exit(main())
