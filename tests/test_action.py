# SPDX-License-Identifier: Apache-2.0
"""Exercise the action in a temporary caller workspace outside the checkout."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RUNNER = Path(__file__).resolve().parents[1] / "run.py"
CAPTURE = "private folder"
LOCAL = {"DWA_CAPTURE": CAPTURE, "DWA_MAX_MISSES": "0"}
TAGS = {"dwa_run": "private-run", "dwa_workload": "private-work",
        "dwa_slot": "private-slot", "dwa_due_ms": "150"}


def point(metric, value, **tags):
    return json.dumps({"metric": metric, "type": "Point", "data": {
        "value": value, "tags": dict(TAGS, **tags)}}) + "\n"


HTTP = point("http_req_duration", 5, status="200", expected_response="true")
RECEIPT = point("dwa_completed_ms", 170)


class ActionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.workspace = self.root / "caller workspace"
        self.plan = self.workspace / CAPTURE / "plan.json"
        self.raw = self.plan.with_name("raw.ndjson")
        self.plan.parent.mkdir(parents=True)
        self.plan.write_text(json.dumps({
            "run": "private-run", "deadline_ms": 20, "workloads": [
                {"workload": "private-work", "group": "private-group",
                 "slots": [{"slot": "private-slot", "due_ms": 150}]}]
        }), encoding="utf-8")
        self.raw.write_text(HTTP + RECEIPT, encoding="utf-8")

    def invoke(self, decision, code, **inputs):
        output = self.root / "outputs"
        summary = self.root / "summary.md"
        for file in (output, summary):
            file.write_text("", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "DWA_"))}
        env.update(GITHUB_WORKSPACE=str(self.workspace), GITHUB_OUTPUT=str(output),
                   GITHUB_STEP_SUMMARY=str(summary), **inputs)
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-S", RUNNER], cwd=self.workspace, env=env,
            capture_output=True, text=True, timeout=10,
        )
        report = summary.read_text(encoding="utf-8")
        raw = output.read_text(encoding="utf-8")
        combined = result.stdout + result.stderr + raw + report
        self.assertEqual(result.returncode, code, combined)
        for private in ("private-", CAPTURE, str(self.root), "dwa_run", "Traceback"):
            self.assertNotIn(private, combined)
        lines = raw.splitlines()
        values = dict(line.split("=", 1) for line in lines)
        self.assertEqual(len(values), len(lines), "duplicate output key")
        self.assertEqual(values["decision"], decision)
        self.assertEqual(values["exit-code"], str(code))
        if decision == "INVALID":
            self.assertEqual(set(values), {"decision", "exit-code", "synthetic"})
        else:
            self.assertEqual(values["synthetic"], inputs.get("DWA_SAMPLE", "false"))
            self.assertEqual(values["max-misses"], inputs["DWA_MAX_MISSES"])
        if inputs.get("DWA_SUMMARY") == "false":
            self.assertEqual(report, "")
        elif decision != "INVALID":
            self.assertIn(decision, report)
        return values

    def test_bundled_sample_and_inclusive_budget(self):
        for limit, decision, code in (("0", "FAIL", 1), ("1", "PASS", 0)):
            values = self.invoke(decision, code, DWA_SAMPLE="true", DWA_MAX_MISSES=limit)
            self.assertEqual((values["requests"], values["deadline-ms"], values["http-misses"],
                              values["scheduled-misses"], values["scheduled-only-misses"]),
                             ("4", "250", "0", "1", "1"))

    def test_receipt_at_deadline_is_late(self):
        values = self.invoke("FAIL", 1, **LOCAL)
        self.assertEqual((values["scheduled-misses"], values["scheduled-only-misses"]), ("1", "1"))
        self.raw.write_text(HTTP + point("dwa_completed_ms", 169), encoding="utf-8")
        self.invoke("PASS", 0, **LOCAL, DWA_SUMMARY="false")

    def test_http_and_scheduled_miss_do_not_double_count(self):
        http = point("http_req_duration", 20, status="200", expected_response="true")
        self.raw.write_text(http + RECEIPT, encoding="utf-8")
        values = self.invoke("FAIL", 1, **LOCAL)
        self.assertEqual((values["http-misses"], values["scheduled-misses"],
                          values["scheduled-only-misses"]), ("1", "1", "0"))

    def test_invalid_selection_or_budget(self):
        for inputs in ({"DWA_MAX_MISSES": "0"}, {"DWA_CAPTURE": CAPTURE}, dict(LOCAL, DWA_SAMPLE="true"),
                       dict(LOCAL, DWA_SUMMARY="maybe"), dict(LOCAL, DWA_SAMPLE="yes")):
            self.invoke("INVALID", 2, **inputs)
        for limit in ("", "-1", "1.0", "01", " 0", "+1"):
            self.invoke("INVALID", 2, DWA_CAPTURE=CAPTURE, DWA_MAX_MISSES=limit)

    def test_paths_must_stay_inside_workspace(self):
        for path in (str(self.plan.parent), "../caller workspace/" + CAPTURE, "missing"):
            self.invoke("INVALID", 2, DWA_CAPTURE=path, DWA_MAX_MISSES="0")
        outside = self.root / "outside.ndjson"
        self.raw.rename(outside)
        self.raw.symlink_to(outside)
        self.invoke("INVALID", 2, **LOCAL)

    def test_unusable_capture_never_gets_a_score(self):
        for capture in ("", HTTP, RECEIPT, HTTP * 2 + RECEIPT, HTTP + RECEIPT * 2,
                        HTTP + point("dwa_completed_ms", 170, dwa_run="other"),
                        HTTP + RECEIPT + point("dropped_iterations", 1),
                        HTTP + RECEIPT + point("http_req_failed", 1)):
            self.raw.write_text(capture, encoding="utf-8")
            self.invoke("INVALID", 2, DWA_CAPTURE=CAPTURE, DWA_MAX_MISSES="99")
        self.raw.write_text(HTTP + RECEIPT, encoding="utf-8")
        self.plan.write_text('{"private-plan":', encoding="utf-8")
        self.invoke("INVALID", 2, **LOCAL)


if __name__ == "__main__":
    unittest.main()
