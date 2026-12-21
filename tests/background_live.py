"""Opt-in checks against one running English Clock window. No UI actions."""

import json
import subprocess
from pathlib import Path

mac = Path.home() / ".codex/skills/dotpilot/scripts/mac"


def run(*args, plan=None, expected=True):
    proc = subprocess.run(
        [mac, *args],
        capture_output=True,
        text=True,
        input=json.dumps(plan) if plan else None,
        timeout=30,
    )
    data = json.loads(proc.stdout)
    assert data["ok"] is expected and (proc.returncode == 0) == expected, data
    return data["result"]


labels = ["World Clock", "Stopwatch"]
single = [run("background", "Clock", name) for name in labels]
plan = [{"background": ["Clock", name]} for name in labels]
group = run("batch", plan=plan)
assert group["verified"] and len(group["steps"]) == 2
for row, check in zip(group["steps"], single):
    assert row["verified"] and row["role"] == check["role"]
    assert isinstance(row["selected"], bool) and row["selected"] == check["selected"]
plan[1] = {"background": ["Clock", "DotPilot Missing Control Fixture"]}
result = run("batch", plan=plan, expected=False)
assert result["stop"] and result["steps"][0]["reason"] == "label_not_found"
assert result["steps"][0]["failed_step"] == 2
print("PASS live Clock controls, selection and missing second label")
