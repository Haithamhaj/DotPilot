"""Local, bounded operations. No arbitrary commands in a batch."""

import json
import plistlib
import re
import subprocess
import sys
import time
from pathlib import Path


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def info(api, name):
    apps = api["apps"]()
    matches = [k for k in apps if api["norm"](k) == api["norm"](name)]
    check(len(matches) == 1, "Unknown, ambiguous or excluded application")
    key = matches[0]
    with (Path(apps[key]) / "Contents/Info.plist").open("rb") as f:
        data = plistlib.load(f)
    return dict(
        name=key,
        bundle=data.get("CFBundleIdentifier"),
        version=data.get("CFBundleShortVersionString"),
        build=data.get("CFBundleVersion"),
    )


def document(api, app, ref):
    check(app == "TextEdit", "Unsupported document editor")
    value = api["editable"](True)
    w = api["frame"](app)
    check(ref == w["ref"] and w.get("focus") == "AXTextArea", "Window or field changed")
    result = api["native"](app, w, "document", data=value.encode())
    check(
        result.get("verified") and api["frame"](app)["ref"] == ref,
        "Inspect document before retry",
    )
    return dict(verified=True, lines=value.count("\n") + 1, saved=False)


def validate(plan, apps):
    check(isinstance(plan, list) and 1 <= len(plan) <= 16, "Expected 1-16 steps")
    background = any(isinstance(item, dict) and "background" in item for item in plan)
    seen = set()
    for step in plan:
        check(isinstance(step, dict) and len(step) == 1, "One action per step")
        op, arg = next(iter(step.items()))
        if background:
            check(
                op in ("info", "background"),
                "Cannot mix background checks with foreground actions",
            )
            if op == "background":
                check(isinstance(arg, list) and len(arg) == 2, "Expected [APP, LABEL]")
                name, arg = arg
                check(isinstance(name, str) and name in apps, "Unknown or excluded application")
                check(
                    isinstance(arg, str)
                    and arg.strip()
                    and arg.isprintable()
                    and len(arg) <= 95,
                    "Invalid label",
                )
                check((name, arg) not in seen, "Duplicate background check")
                seen.add((name, arg))
                continue
        check(op in ("open", "info", "find", "press", "tab", "read"), "Unsupported step")
        check(
            isinstance(arg, str) and arg.strip() and arg.isprintable() and len(arg) <= 95,
            "Invalid label",
        )
        if op in ("open", "info"):
            check(arg in apps, "Unknown or excluded application")
    check(background or "open" in plan[0] or "info" in plan[0], "Start with open or info")


def match(api, state, label):
    norm = api["norm"]
    nodes = [n for n in state["nodes"] if norm(n["label"]) == norm(label)]
    check(len(nodes) <= 1, "ambiguous")
    return nodes[0] if nodes else None


# Only fixed reason codes enter receipts. Native text can contain private data.
BACKGROUND_ERRORS = {
    "Label not found": "label_not_found",
    "Ambiguous label": "ambiguous_label",
    "Target changed": "target_changed",
    "Inspection timed out": "inspection_timeout",
    "Stopped: focus or application changed": "focus_changed",
    "Window changed": "window_changed",
    "Expected a single window": "window_not_unique",
    "Expected one running app": "app_not_unique",
    "Expected background application": "app_in_foreground",
    "Accessibility unavailable": "accessibility_unavailable",
    "Unexpected owner": "owner_changed",
    "Session unavailable": "session_unavailable",
    "Inspection limit": "inspection_limit",
    "Invalid checks": "invalid_checks",
}


class BackgroundFailure(ValueError):
    def __init__(self, reason="background_unverified", offset=None):
        super().__init__(reason)
        self.offset = offset


def background_checks(api, app, labels):
    helper = Path(api["driver"]).with_name("background")
    cmd = [str(helper), api["apps"]()[app], json.dumps(labels, ensure_ascii=False), "checks"]
    try:
        proc = api.get("run_helper", subprocess.run)(cmd, capture_output=True, timeout=9)
        data = json.loads(proc.stdout)
    except subprocess.TimeoutExpired:
        raise BackgroundFailure("inspection_timeout") from None
    except (OSError, ValueError):
        raise BackgroundFailure() from None
    if not isinstance(data, dict):
        raise BackgroundFailure()
    if proc.returncode or "error" in data:
        offset = data.get("index")
        if type(offset) is not int or not 0 <= offset < len(labels):
            offset = None
        message = data.get("error")
        raise BackgroundFailure(
            (
                BACKGROUND_ERRORS.get(message, "background_unverified")
                if isinstance(message, str)
                else "background_unverified"
            ),
            offset,
        )
    return data


def batch(api, plan, *, inspect_group=background_checks):
    validate(plan, api["apps"]())
    owner = None
    pending = []
    main = api["main"]
    steps = []
    app = window = None
    snapshot = None
    for idx, instruction in enumerate(plan):
        op, arg = next(iter(instruction.items()))
        step = dict(op=op, verified=False)
        steps.append(step)
        try:
            if op not in ("find", "read"):
                snapshot = None
            if window and op in ("open", "info"):
                check(api["frame"](app)["ref"] == window, "focus_changed")
            if op == "background":
                if not pending:
                    labels = [arg[1]]
                    for following in plan[idx + 1 :]:
                        pair = following.get("background")
                        if pair is None or pair[0] != arg[0]:
                            break
                        labels.append(pair[1])
                    evidence = inspect_group(api, arg[0], labels)
                    pending = evidence.get("checks")
                    check(
                        evidence.get("verified") is True
                        and isinstance(pending, list)
                        and len(pending) == len(labels),
                        "background_unverified",
                    )
                    if owner is None:
                        owner = evidence.get("owner")
                    check(
                        type(owner) is int and owner > 0 and evidence.get("owner") == owner,
                        "focus_changed",
                    )
                control = pending.pop(0)
                step.update(route="background", role=control["role"])
                for field in ("selected", "enabled"):
                    if isinstance(control.get(field), bool):
                        step[field] = control[field]
            elif op == "info":
                step.update(result=info(api, arg), route="bundle")
            elif op == "open":
                known = (
                    idx + 1 < len(plan) and "tab" in plan[idx + 1]
                    and "familiar_tab" in api and api["familiar_tab"](arg)
                    and api["same"](api["front"](), api["apps"]()[arg])
                )
                if known:
                    step["memory_used"] = True
                else:
                    main("open", arg)
                app = arg
                first = api["frame"](app)
                if "id" in first and "pid" in first:
                    settled = api["frame"](app)
                    check(
                        (first["id"], first["pid"]) == (settled["id"], settled["pid"]),
                        "focus_changed",
                    )
                    if first["ref"] != settled["ref"]:
                        time.sleep(0.15)
                        check(api["frame"](app)["ref"] == settled["ref"], "focus_changed")
                    first = settled
                window = first["ref"]
                step.update(route="already_front" if known else "workspace")
            else:
                check(window is not None, "missing_open")
                lookup_started = time.monotonic()
                if snapshot is None:
                    snapshot = api["stable"](app)
                state = snapshot
                if op not in ("find", "read"):
                    snapshot = None
                target = match(api, state, arg) if op != "read" else None
                if op == "find" and target is None:
                    snapshot = None
                    pic = main("ocr", app)
                    check(pic.get("ref") == window, "focus_changed")
                    hits = [
                        line
                        for line in pic["lines"]
                        if api["norm"](line[0]) == api["norm"](arg)
                    ]
                    check(len(hits) == 1 and hits[0][3] >= 0.85, "no_unique_visual_match")
                    step.update(route="ocr", label=arg)
                elif op == "read":
                    matches = [
                        n for n in state["nodes"] if n["role"] == arg and n["label"].strip()
                    ]
                    check(
                        len(matches) == 1
                        and arg in ("Heading", "StaticText", "RadioButton", "Slider"),
                        "ambiguous_read",
                    )
                    step.update(route="controls", label=api["short"](matches[0]))
                else:
                    check(target is not None, "missing_label")
                    step.update(route="controls", label=arg)
                    if op == "press":
                        check(
                            app == "Calculator"
                            and (
                                re.fullmatch(r"[0-9+\-−×÷=.%*/]", arg)
                                or arg
                                in (
                                    "Add",
                                    "Subtract",
                                    "Multiply",
                                    "Divide",
                                    "Equals",
                                    "Point",
                                    "Percent",
                                    "All Clear",
                                    "Open Parenthesis",
                                    "Close Parenthesis",
                                )
                            )
                            and target["role"] == "Button"
                            and target.get("press"),
                            "unsupported_press",
                        )
                    if op == "tab":
                        check(
                            target["role"] == "Tab"
                            or (target["role"] == "RadioButton" and target.get("press")),
                            "unsupported_tab",
                        )
                    if op in ("press", "tab"):
                        if op == "tab" and target.get("selected"):
                            step["route"] = "already_selected"
                        else:
                            check(api["frame"](app)["ref"] == window, "focus_changed")
                            route = "press" if target.get("press") else "select"
                            step["route"] = route
                            token = api["row"](state, target)[0]
                            if op == "tab" and route == "press" and "basic" in api:
                                snapshot = api["basic"]("press", app, token, return_state=True)
                            else:
                                outcome = main(route, app, token)
                            if op == "tab":
                                if snapshot is None:
                                    snapshot = api["stable"](app)
                                current = match(api, snapshot, arg)
                                if not (current and current.get("selected")):
                                    time.sleep(0.28)
                                    check(api["frame"](app)["ref"] == window, "focus_changed")
                                    snapshot = api["stable"](app)
                                    current = match(api, snapshot, arg)
                                check(
                                    current
                                    and current["role"] == target["role"]
                                    and current.get("selected"),
                                    "selection_unconfirmed",
                                )
                                step["evidence"] = "selected_control"
                            else:
                                check(outcome.get("changed"), "change_unconfirmed")
                                step["evidence"] = "interface_changed"
                    if op == "find":
                        step["selected"] = bool(target.get("selected"))
                        step["role"] = target["role"]
                        step["pressable"] = bool(target.get("press"))
                        if isinstance(target.get("enabled"), bool):
                            step["enabled"] = target["enabled"]
                if (
                    snapshot is None
                    or idx + 1 == len(plan)
                    or not set(plan[idx + 1]).intersection(("find", "read"))
                ):
                    check(api["frame"](app)["ref"] == window, "focus_changed")
            step["verified"] = True
            if op in ("tab", "find") and "observed_lookup" in api:
                role = "Tab" if op == "tab" else target["role"] if target else "StaticText"
                route = "controls" if target else "visual"
                step["learned"] = api["observed_lookup"](app, role, lookup_started, route)
        except BackgroundFailure as exc:
            step["reason"] = str(exc)
            if exc.offset is not None:
                step["failed_step"] = idx + exc.offset + 1
            return dict(verified=False, steps=steps, stop=True)
        except Exception as e:
            msg = str(e)
            step["reason"] = (
                msg
                if msg
                in (
                    "ambiguous",
                    "focus_changed",
                    "missing_open",
                    "no_unique_visual_match",
                    "ambiguous_read",
                    "missing_label",
                    "unsupported_press",
                    "unsupported_tab",
                    "selection_unconfirmed",
                    "change_unconfirmed",
                    "background_unverified",
                )
                else "inspection_or_action_failed"
            )
            return dict(verified=False, steps=steps, stop=True)
    return dict(verified=True, steps=steps)


def dispatch(api, op, *args):
    if op == "info":
        return info(api, *args)
    if op == "document":
        return document(api, *args)
    check(not args, "Pass the plan as JSON on stdin")
    plan = json.loads(sys.stdin.buffer.read(8193).decode())
    started = time.monotonic()
    result = batch(api, plan)
    if "record_batch" in api:
        app = next(iter(plan[0].values()))
        if "background" in plan[0]:
            app = app[0]
        result["metrics_saved"] = api["record_batch"](
            app,
            ["batch/" + step["op"] for step in result["steps"]],
            result["verified"],
            started,
        )
    return result
