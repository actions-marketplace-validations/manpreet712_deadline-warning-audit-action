# SPDX-License-Identifier: Apache-2.0
"""Apply an inclusive scheduled-miss budget to a completed single k6 run."""

import os
from pathlib import Path
import re
import sys

# Isolated Python loads the bundled evaluator, independent of the caller's code.
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from audit_k6 import single_report

MESSAGES = {
    "PASS": "Scheduled misses are within budget.",
    "FAIL": "Scheduled misses exceed the budget.",
    "INVALID": "No score. Check the inputs, plan and full tagged export.",
}
EXITS = {"PASS": 0, "FAIL": 1, "INVALID": 2}


def flag(name, default):
    value = os.getenv(name, default)
    if value not in ("true", "false"):
        raise ValueError("expected a boolean flag")
    return value == "true"


def capture_files(sample):
    name = os.getenv("DWA_CAPTURE", "")
    if sample:
        if name:
            raise ValueError("ambiguous capture")
        base = folder = ROOT / "examples"
    else:
        relative = Path(name)
        base = Path(os.environ["GITHUB_WORKSPACE"])
        if not name or relative.is_absolute() or ".." in relative.parts or not base.is_absolute():
            raise ValueError("expected a workspace directory")
        base = base.resolve(strict=True)
        folder = (base / relative).resolve(strict=True)
        if not folder.is_relative_to(base) or not folder.is_dir():
            raise ValueError("invalid capture directory")
    paths = [(folder / f).resolve(strict=True) for f in ("plan.json", "raw.ndjson")]
    if not all(p.is_relative_to(base) and p.is_file() for p in paths):
        raise ValueError("invalid capture files")
    return paths


def assess(sample):
    raw_budget = os.getenv("DWA_MAX_MISSES", "")
    if not re.fullmatch(r"0|[1-9][0-9]*", raw_budget):
        raise ValueError("expected a nonnegative integer")
    budget = int(raw_budget)
    evidence = single_report(*capture_files(sample))
    misses = evidence["scheduled_misses"]
    decision = "FAIL" if misses > budget else "PASS"
    return decision, {
        "requests": evidence["requests"],
        "deadline-ms": evidence["deadline_ms"],
        "http-misses": evidence["http_at_or_above_deadline"],
        "scheduled-misses": misses,
        "scheduled-only-misses": evidence["scheduled_only_misses"],
        "max-misses": budget,
    }


def report(decision, metrics, sample, summary):
    code = EXITS[decision]
    fields = {"decision": decision, "exit-code": code, "synthetic": str(sample).lower(), **metrics}
    title = f"Deadline Warning Audit · {decision}"
    source = "Bundled synthetic example" if sample else "Workspace capture"
    if summary:
        lines = [f"### {title}", "", source, "", MESSAGES[decision]]
        if metrics:
            lines.extend([
                "", f"{metrics['requests']} requests checked. A duration of "
                f"{metrics['deadline-ms']} ms or more counts as late.", "",
                "| Measurement | Count |", "| --- | ---: |",
                f"| HTTP duration misses | {metrics['http-misses']} |",
                f"| Scheduled arrival to receipt misses | {metrics['scheduled-misses']} |",
                f"| Misses visible only from scheduled arrival | {metrics['scheduled-only-misses']} |",
                f"| Allowed scheduled misses | {metrics['max-misses']} |",
            ])
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n\n")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        for field, value in fields.items():
            stream.write(f"{field}={value}\n")
    print(f"{title} · {source}. {MESSAGES[decision]}")
    return code


def main():
    sample = summary = False
    try:
        summary = flag("DWA_SUMMARY", "true")
        sample = flag("DWA_SAMPLE", "false")
        decision, metrics = assess(sample)
    except (OSError, ValueError, OverflowError, KeyError, RuntimeError):
        decision, metrics = "INVALID", {}
    try:
        return report(decision, metrics, sample, summary)
    except (OSError, ValueError, KeyError):
        print("Could not write the GitHub Actions result.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
