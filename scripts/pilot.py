"""Select a command and emit a redacted operation receipt."""

import datetime
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

# Isolated Python omits the launcher directory from its import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import actions
import archive
from dotpilot.controls import foreground, prepare, remember_search, search_ticket
from dotpilot.desktop import (
    apps,
    basic,
    editable,
    frame,
    front,
    invoke,
    native,
    norm,
    require,
    row,
    same,
    short,
    stable,
    widget,
)
from dotpilot.flow import flow
from dotpilot.media import capabilities, transcript, web_read
from dotpilot.memory import assist, familiar_tab, observed_lookup, ordered_routes, record_batch, remember
from dotpilot.memory import record_search_focus, search_focus_hint
from dotpilot.messaging import bound, checkdraft, verify_target
from dotpilot.monitor import background, live_wait
from dotpilot.navigation import navigation
from dotpilot.runtime import driver, root
from dotpilot.search import SearchFailure, date_hint, search_level, search_reason
from dotpilot.visual import locate, nav_reason, visual_nav


def services():
    """Supply only the operations available to local plans."""
    return dict(
        apps=apps,
        basic=basic,
        driver=driver,
        editable=editable,
        frame=frame,
        front=front,
        main=main,
        native=native,
        norm=norm,
        record_batch=record_batch,
        observed_lookup=observed_lookup,
        familiar_tab=familiar_tab,
        root=root,
        row=row,
        same=same,
        short=short,
        stable=stable,
    )


def main(op, *args):
    if op in ("background", "background-tab"):
        require(len(args) == 2, "Expected APP LABEL")
        return background(op, *args)
    if op == "capabilities":
        return capabilities()
    if op == "webview":
        return web_read()
    if op == "watch":
        require(len(args) == 3, "Use watch APP change|text SECONDS")
        return live_wait(*args)
    if op == "info" and len(args) > 1:
        return actions.batch(services(), [{"info": name} for name in args])

    if op in ("info", "document", "batch"):
        return actions.dispatch(services(), op, *args)
    if op == "datehint":
        require(len(args) == 2 and args[0] == "Messages", "Use datehint Messages TOKEN")
        return date_hint(widget(stable(args[0]), args[1]))

    if op == "locate":
        require(len(args) == 1, "Use locate APP")
        return locate(args[0])
    if op == "transcript":
        return transcript(*args)
    if op == "archive":
        return archive.main(root, *args)

    if op == "flow":
        require(not args, "Pass plan on stdin")
        return flow(services())
    if op == "route":
        from dotpilot.routing import route
        return route(root / "execution-memory", *args)
    if op == "prepare":
        return prepare(*args)
    if op == "checkdraft":
        return checkdraft(*args)

    if op == "globalsearch":
        require(len(args) == 2 and args[0] == "WhatsApp", "Use globalsearch WhatsApp QUERY")
        search_ticket().unlink(missing_ok=True)
        window = frame("WhatsApp")["ref"]
        base = root / "execution-memory"
        env = {k: v for k, v in os.environ.items() if not k.startswith("DP_SEARCH_")}
        env.update(search_focus_hint(base))
        started = time.monotonic()
        cp = subprocess.run(
            [str(Path(driver).with_name("sidebar"))],
            env=env,
            input=args[1].encode(),
            capture_output=True,
            timeout=20,
        )
        require(cp.returncode == 0, "Search interrupted. Inspect before retrying.")
        state = json.loads(cp.stdout)
        if "error" in state:
            err = SearchFailure(state["error"])
            err.stage = "after_input" if state.get("posted") else "before_input"
            raise err
        remember_search(state, window)
        state["learned"] = record_search_focus(base, state, started)
        return state
    if op == "assist":
        return assist(services(), root / "execution-memory", *args)
    if op in ("look", "navigate"):
        require(
            len(args) in ((1,) if op == "look" else (4, 5)),
            "Use look APP or navigate APP REF X Y [EXPECTED_LABEL]",
        )
        return visual_nav(*args)
    if op in ("chatrow", "chatsearch"):
        return navigation(op, *args)
    if op == "windows":
        return invoke("native", "windows")["apps"]
    if op in ("open", "probe", "apps", "search", "dismiss", "press", "scroll"):
        return basic(op, *args)
    return foreground(op, args)


RECEIPT_COMMANDS = frozenset(
    [
        "apps",
        "archive",
        "arrow",
        "assist",
        "background",
        "background-tab",
        "batch",
        "box",
        "capabilities",
        "capture-test",
        "chatrow",
        "chatsearch",
        "checkdraft",
        "route",
        "prepare",
        "click",
        "datehint",
        "dismiss",
        "document",
        "double",
        "draft",
        "drag",
        "flow",
        "focus",
        "frame",
        "globalsearch",
        "info",
        "key",
        "list",
        "locate",
        "look",
        "mark",
        "move",
        "navigate",
        "note",
        "ocr",
        "open",
        "panes",
        "press",
        "probe",
        "raise",
        "read",
        "right",
        "scroll",
        "search",
        "select",
        "send",
        "shot",
        "target",
        "transcript",
        "type",
        "watch",
        "webview",
        "wheel",
        "windows",
        "write",
    ]
)

# Keep arbitrary labels, names and helper output out of persistent receipts.
CHAT_FAILURES = {
    "New chat still visible": "picker_still_visible",
    "New chat picker not verified": "picker_unverified",
    "Expected a contact button": "not_contact_button",
    "Contact name required": "missing_name",
    "Contact name mismatch": "name_mismatch",
    "Ambiguous name": "ambiguous_name",
    "Not a contact": "not_contact",
    "Expected a contact group": "missing_group",
    "Unexpected contact geometry": "unexpected_geometry",
    "No distinct row surface": "no_row_surface",
    "Window geometry mismatch": "window_mismatch",
    "No unique active chat panel": "panel_not_unique",
    "Active chat title does not match": "title_mismatch",
    "Self-chat selection missing": "self_selection_missing",
    "Self-chat selection ambiguous": "self_selection_ambiguous",
    "Self-chat panel mismatch": "self_panel_mismatch",
    "Focus changed": "focus_changed",
    "Panel recipient mismatch": "panel_mismatch",
    "No unique message composer": "composer_not_unique",
    "Unverified recipient panel": "panel_unverified",
    "Active recipient not verified": "recipient_unverified",
    "Unsupported messaging application": "unsupported_app",
}


def chat_failure(error):
    prefix = "Click performed, navigation unverified: "
    code = CHAT_FAILURES.get(error.removeprefix(prefix), "unverified")
    return "after_click_" + code if error.startswith(prefix) else code


if __name__ == "__main__":
    started = time.monotonic()
    stage = "unknown"
    learned = None
    if sys.argv[1:2] == ["--learn"]:
        from dotpilot.routing import learn
        if len(sys.argv) < 4:
            sys.exit("Expected --learn EVENT COMMAND ...")
        learned = learn(root / "execution-memory", sys.argv[2])
        del sys.argv[1:3]
    op = sys.argv[1] if len(sys.argv) > 1 else "probe"
    try:
        result = main(op, *sys.argv[2:])
        ok = (
            result.get("verified") is True
            if op in ("flow", "batch") or (op == "info" and "steps" in result)
            else True
        )
    except Exception as e:
        if isinstance(e, SearchFailure):
            stage = e.stage
        ok = False
        result = str(e) if isinstance(e, ValueError) else type(e).__name__
    item = dict(
        receipt="DP-" + uuid.uuid4().hex[:12],
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        op=op if op in RECEIPT_COMMANDS else "unknown",
        ok=ok,
    )
    item["elapsed_ms"] = round((time.monotonic() - started) * 1000)
    if learned is not None:
        item["feedback"] = learned
    if op == "prepare" and len(sys.argv) == 4 and sys.argv[2] in ("WhatsApp", "Messages", "DotPilotInbox"):
        record_batch(sys.argv[2], ["prepare"], ok, started)
    if ok and op == "info" and len(sys.argv) == 3 and result.get("version"):
        record_batch(result["name"], ["info"], True, started)
    if ok and op == "target":
        item["search_closed"] = result.get("search_closed", False)
    if not ok and op in ("chatrow", "target"):
        item["reason"] = chat_failure(result)
    if ok and op == "list" and len(sys.argv) == 4 and len(result) == 1:
        if norm(sys.argv[3]) and norm(result[0][2]) == norm(sys.argv[3]):
            item["learned"] = observed_lookup(sys.argv[2], result[0][1], started)
    if op == "watch" and ok:
        item.update(event=result.get("event"), frames=result.get("frames"))
    if op == "navigate" and ok:
        item["label_evidence"] = result.get("label_evidence", "unavailable")
    if op in ("batch", "info") and isinstance(result, dict) and "steps" in result:
        item["steps"] = [
            {
                k: v
                for k, v in step.items()
                if k in ("op", "route", "verified", "reason", "failed_step", "learned", "memory_used")
            }
            for step in result["steps"]
        ]
    if op in ("locate", "navigate"):
        if not ok:
            item["reason"] = nav_reason(result)
        elif op == "locate":
            item["match"] = result["match"]
        else:
            item["evidence"] = "new_view" if result.get("after") else "no_followup"
    if op == "flow" and isinstance(result, dict):
        item["observations"] = len(result["steps"])
        item["recovered"] = sum(
            t["verified"] and len(t["attempts"]) > 1 for t in result["steps"]
        )
        if not ok:
            item["reason"] = result["reason"]
    if op in ("checkdraft", "prepare"):
        item["evidence"] = "draft_only" if ok else "unverified"
    if op == "globalsearch":
        item["evidence"] = search_level(ok, result)
        if ok:
            item["reused"] = bool(result.get("reused"))
        else:
            item.update(reason=search_reason(result), stage=stage)
    if op == "datehint" and ok:
        item["evidence"] = result.get("reason", "system")
    with (root / "dotpilot-runs.jsonl").open("a") as f:
        f.write(json.dumps(item) + "\n")
    if op == "route" and ok:
        print(json.dumps(result, separators=(",", ":")))
    else:
        print(json.dumps(dict(**item, result=result), ensure_ascii=False))
    sys.exit(0 if ok else 1)
