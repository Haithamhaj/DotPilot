"""Bounded foreground observation and background control checks."""

import sys
import json
import time
import subprocess
from pathlib import Path
from dotpilot.runtime import driver
from dotpilot.desktop import apps, frame, front, require, same, short, stable
from dotpilot.visual import vcall
from dotpilot.memory import record_batch


def live_wait(app, mode, seconds):
    require(
        mode in ("change", "text") and seconds.isdecimal() and 1 <= int(seconds) <= 60,
        "Expected change/text and 1-60 seconds",
    )
    q = sys.stdin.buffer.read(801).decode("utf8") if mode == "text" else ""
    require(
        mode == "change" or (q.isprintable() and q.strip() and len(q) <= 180),
        "Expected a visible UI label",
    )
    f = front()
    require(app in apps() and same(f, apps()[app]), "App must already be in front")
    pid = f["pid"]
    w = vcall(pid, "view")

    def labels():
        state = stable(app)
        require(state["pid"] == pid, "Focus changed")
        return {
            short(n)
            for n in state["nodes"]
            if n["role"] in ("StaticText", "Button", "Heading", "RadioButton", "Tab")
            and short(n)
        }

    if mode == "change":
        before_window = frame(app)
        require(
            before_window["id"] == w["id"] and before_window.get("focus") != "Secure",
            "Window changed or secure input",
        )
        before = labels()
    exe = Path(driver).with_name("watch")
    cp = subprocess.run(
        [exe, str(pid), mode, str(w["id"]), seconds],
        input=q.encode(),
        capture_output=True,
        timeout=int(seconds) + 6,
    )
    require(cp.returncode == 0, "Stream failed")
    result = json.loads(cp.stdout)
    require("error" not in result, result.get("error", "Stream unavailable"))
    if mode == "change" and result.get("event") in ("change", "timeout"):

        def check_window():
            current = frame(app)
            require(
                current["ref"] == before_window["ref"] and current.get("focus") != "Secure",
                "Window changed or secure input",
            )

        check_window()
        after = labels()
        confirmed = labels()
        check_window()
        new = sorted((after & confirmed) - before)
        gone = sorted(before - (after | confirmed))
        if result["event"] == "timeout" and (new or gone):
            result.update(event="labels_changed_at_end", matched=True)
        result.update(
            appeared=new[:8],
            disappeared=gone[:8],
            evidence="stable_label_delta" if new or gone else "pixels_only",
        )
    return result


def background(op, app, label):
    paths = apps()
    require(
        app in paths and label.isprintable() and 0 < len(label.strip()) <= 95,
        "Expected allowed app and short control label",
    )
    tab = op == "background-tab"
    if tab:
        require(
            app == "Clock" and label in ("World Clock", "Stopwatch"),
            "Only Clock World Clock or Stopwatch",
        )
    cmd = [Path(driver).with_name("background"), paths[app], label]
    if tab:
        cmd.append("clock-tab")
    started = time.monotonic()
    verified = False
    try:
        cp = subprocess.run(cmd, capture_output=True, timeout=9)
        result = json.loads(cp.stdout)
        require(
            cp.returncode == 0 and result.get("verified") is True,
            result.get("error", "Inspect before retry"),
        )
        verified = True
        return result
    finally:
        record_batch(app, [op], verified, started)
