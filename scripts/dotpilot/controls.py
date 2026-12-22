"""Dispatch commands tied to the current foreground window."""

import time
import subprocess
import json
from pathlib import Path
from dotpilot.runtime import root, driver

from dotpilot.desktop import (
    capture,
    editable,
    frame,
    invoke,
    native,
    norm,
    require,
    row,
    short,
    stable,
)
from dotpilot.messaging import checkdraft, edit_control, verify_target


def search_ticket():
    return root / "active-sidebar.json"


def remember_search(state, window):
    stamp = state.pop("_stamp", "")
    if not (window and state.get("menu") and state.get("input_verified")
            and not state.get("reused") and len(stamp) == 44):
        return
    try:
        with search_ticket().open("x") as out:
            json.dump([time.time(), window, stamp], out)
    except OSError:
        pass  # A completed search must not be retried on a storage error.


def mirrored_selection(d, recipient):
    selected = [n for n in d["nodes"] if n.get("selected") and norm(short(n)) == norm(recipient)]
    return (len(selected) == 2 and {n["role"] for n in selected} == {"GenericElement", "StaticText"}
            and selected[0].get("rect") and selected[0]["rect"] == selected[1].get("rect")
            and selected[0].get("parent", -1) >= 0
            and selected[0]["parent"] == selected[1].get("parent")
            and not any(n.get("content") for n in d["nodes"] if n["role"] == "TextArea"))


def close_owned_search(window, allow_refresh):
    ticket = search_ticket()
    try:
        if not ticket.exists() and allow_refresh:
            mode, stamp = "--refresh-empty", ""
        else:
            started, ref, stamp = json.loads(ticket.read_text())
            ticket.unlink()
            if ref != window or not 0 <= time.time() - started <= 90:
                return False
            mode = "--close-owned"
        result = subprocess.run(
            [str(Path(driver).with_name("sidebar")), mode],
            input=stamp.encode(), capture_output=True, timeout=6,
        )
        return result.returncode == 0 and json.loads(result.stdout).get("closed") is True
    except (OSError, ValueError, TypeError, AttributeError, subprocess.TimeoutExpired):
        return False


def prepare(app, recipient):
    """Compose once in the active chat. Submission stays a separate operation."""
    require(app in ("WhatsApp", "Messages", "DotPilotInbox"), "Unsupported app")
    text = editable(True)
    window = frame(app)
    target = foreground("target", [app, recipient])
    require(target["empty"], "Existing draft")
    require(frame(app)["ref"] == window["ref"], "Window changed")
    args = [app, target["composer"], recipient]
    draft = edit_control("draft", app, window, args, draft_text=text)
    result = checkdraft(app, draft["token"], recipient, expected=text)
    require(frame(app)["ref"] == window["ref"], "Window changed. Inspect draft")
    return dict(result, token=draft["token"], search_closed=target["search_closed"])


def foreground(op, args):
    app = args[0]
    w = frame(app)
    if op == "target":
        d = stable(app)
        closed = False
        try:
            box = verify_target(d, args[1])
        except ValueError as exc:
            if str(exc) == "Self-chat selection ambiguous" and app == "WhatsApp":
                require(frame(app)["ref"] == w["ref"], "Focus changed")
                if not close_owned_search(w["ref"], mirrored_selection(d, args[1])):
                    raise
                closed = True
            elif str(exc) == "Self-chat selection missing":
                time.sleep(0.25)
            else:
                raise
            require(frame(app)["ref"] == w["ref"], "Focus changed")
            fresh = stable(app)
            require(fresh["pid"] == d["pid"], "Focus changed")
            box = verify_target(fresh, args[1])
            require(frame(app)["ref"] == w["ref"], "Focus changed")
            d = fresh
        require(box is not None, "No verified composer")
        return dict(
            verified=True,
            search_closed=closed,
            composer=row(d, box)[0],
            empty=not box.get("content"),
            focused=bool(box.get("focused")),
        )
    if op == "frame":
        return w
    if op == "panes":
        return invoke("native", "panes", w["id"])
    if op == "raise":
        require(w["ref"] == args[1], "Window changed")
        return native(app, w, "raise", int(args[2]), args[3])
    if op in ("shot", "ocr", "capture-test"):
        return capture(app, w, op)
    if op == "list":
        d = stable(app)
        needle = norm(args[1]) if len(args) > 1 else ""
        return [
            row(d, n)
            for n in d["nodes"]
            if needle in norm(n["label"])
            and (
                short(n)
                or n.get("search")
                or n["role"] in ("TextArea", "TextField", "ScrollArea", "Slider")
            )
        ][:125]
    if op in ("read", "focus", "select", "write", "draft", "send"):
        return edit_control(op, app, w, args)
    return keyboard_or_pointer(op, app, w, args)


def keyboard_or_pointer(op, app, w, args):
    require(w["ref"] == args[1], "Window changed. Get a new frame.")
    rest = args[2:]
    if op == "key":
        (key,) = rest
        allow = (
            "cmd+a cmd+c cmd+v cmd+x cmd+z cmd+shift+z cmd+f cmd+g cmd+l cmd+t "
            "cmd+shift+t cmd+n cmd+r cmd+b cmd+i cmd+u cmd+k cmd+minus cmd+equal cmd+0 "
            "cmd+left cmd+right cmd+up cmd+down cmd+shift+left cmd+shift+right "
            "shift+left shift+right shift+up shift+down alt+left alt+right left right "
            "up down pageup pagedown home end escape tab shift+tab delete"
        ).split()
        require(key in allow, "Unsupported shortcut. Use send for an authorized message.")
        require(
            key not in ("cmd+v", "cmd+x", "delete")
            or w.get("focus") in ("AXTextField", "AXTextArea", "AXComboBox"),
            "Select an editable field",
        )
        return native(app, w, op, key)
    if op == "type":
        s = editable()
        result = native(app, w, "type", data=s.encode())
        result["verified_present"] = any(
            n.get("focused") and s in n.get("content", "") for n in stable(app)["nodes"]
        )
        return result
    sizes = dict(
        click=2, double=2, right=2, move=2, mark=2, note=2, box=4, arrow=4, drag=4, wheel=4
    )
    require(op in sizes and len(rest) == sizes[op], "Bad command or coordinate count")
    xy = list(map(int, rest))
    if op == "wheel":
        require(max(map(abs, xy[2:])) <= 2000, "Scroll limit")
    result = native(app, w, op, *xy, data=editable().encode() if op == "note" else b"")
    if op in ("click", "double", "right"):
        result["verified"] = False
    return result
