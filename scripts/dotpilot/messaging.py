"""Verify recipients and drafts before editing or submitting messages."""

import json
import time
import hashlib
import re
from dotpilot.runtime import root
from dotpilot.desktop import (
    ax,
    clean,
    editable,
    frame,
    invoke,
    native,
    norm,
    require,
    row,
    short,
    stable,
    widget,
)


def verify_target(d, recipient):
    require(recipient.strip() and len(recipient) >= 2, "Recipient required")
    ns = d["nodes"]
    target = norm(recipient)
    identity = norm(d.get("bundle_id", ""))
    headers = [norm(n["label"]) for n in ns if n["role"] in ("Heading", "Window")]
    if identity in {"net.whatsapp.whatsapp", "net.whatsapp.whatsappdesktop"}:
        areas = [
            n
            for n in ns
            if n["role"] == "Group"
            and norm(n["label"]).startswith(
                ("messages in chat with ", "الرسائل في الدردشة مع ")
            )
        ]
        require(len(areas) == 1, "No unique active chat panel")
        area = areas[0]

        def in_panel(n, top=False):
            if not area.get("rect") or not n.get("rect"):
                return False
            x, y, w, h = area["rect"]
            a, b, c, e = n["rect"]
            return x <= a + c / 2 < x + w and y <= b + e / 2 < y + (min(h, 110) if top else h)

        titles = [
            n
            for n in ns
            if n["role"] == "Button"
            and n["parent"] == area["parent"]
            and in_panel(n, True)
            and norm(n["label"]) == target
        ]
        require(len(titles) == 1, "Active chat title does not match")
        name = norm(area["label"])
        if target.endswith(" (you)"):
            selected = [n for n in ns if n.get("selected") and norm(short(n)) == target]
            require(name in ("messages in chat with you", "messages in chat with " + target),
                    "Self-chat panel mismatch")
            require(selected, "Self-chat selection missing")
            require(len(selected) == 1, "Self-chat selection ambiguous")
        else:
            require(
                name in ("messages in chat with " + target, "الرسائل في الدردشة مع " + target),
                "Panel recipient mismatch",
            )
        boxes = [
            n
            for n in ns
            if n["role"] == "TextArea"
            and n["parent"] == area["parent"]
            and in_panel(n)
            and not n.get("search")
        ]
        require(len(boxes) == 1, "No unique message composer")
        return boxes[0]
    if identity == "local.dotpilot.dotpilotinbox":
        require(target == "dotpilotinbox" and target in headers, "Wrong test inbox")
    else:
        require(identity in {"com.apple.mobilesms", "com.apple.ichat"},
                "Unsupported messaging application")
        require(headers.count(target) == 1, "Active recipient not verified")
    boxes = [
        node for node in ns
        if node["role"] == "TextArea" and not node.get("search")
        and not re.search("search|بحث", node["label"], re.I)
    ]
    require(len(boxes) == 1, "No unique message composer")
    box = boxes[0]
    if identity != "local.dotpilot.dotpilotinbox":
        panels = [
            node for node in ns if node["role"] == "Group"
            and norm(node["label"]) in ("messages in chat with " + target, "الرسائل في الدردشة مع " + target)
        ]
        require(len(panels) == 1 and box.get("parent") is not None
                and box["parent"] == panels[0].get("id"), "Unverified recipient panel")
    return box


def bound(d, recipient, n):
    box = verify_target(d, recipient)
    require(box == n, "Not the verified message composer")


def checkdraft(app, token, recipient, *, expected=None):
    if expected is None:
        expected = editable(True)
    w = frame(app)
    for _ in range(2):
        d = stable(app)
        n = widget(d, token)
        bound(d, recipient, n)
        require(
            n["role"] in ("TextField", "TextArea")
            and n.get("focused")
            and not n.get("search")
            and not re.search(r"search|بحث", n["label"], re.I),
            "Not a focused composer",
        )
        require(n.get("content") == expected, "Draft changed. Do not retry")
        require(frame(app)["ref"] == w["ref"], "Window changed")
    return dict(verified=True, scope="draft_only", submitted=False)


def recover_composer(app, window, original, after, recipient):
    """One click only when AX accepted focus but left the WhatsApp group focused."""
    def verified(snapshot):
        require(snapshot["pid"] == window["pid"], "Focus changed")
        editor = verify_target(snapshot, recipient)
        require(
            editor["role"] == "TextArea" and editor.get("rect")
            and not editor.get("search") and editor.get("content") == ""
            and all(editor[k] == original[k] for k in ("id", "parent", "rect", "role")),
            "Composer changed",
        )
        return editor

    require(app == "WhatsApp" and original.get("content") == "", "Existing draft")
    editor = verified(after)
    current = frame(app)
    require(current["ref"] == window["ref"] and current.get("focus") == "AXGroup"
            and not editor.get("focused"), "Focus changed")
    titles = [n["label"] for n in after["nodes"] if n["role"] == "Button"
              and n["parent"] == editor["parent"] and norm(n["label"]) == norm(recipient)]
    require(len(titles) == 1, "Active chat title does not match")
    spec = dict(pid=after["pid"], window=window["id"], title=titles[0],
                **{k: editor[k] for k in ("id", "parent", "rect")})
    result = invoke("focus-composer", window["id"], data=json.dumps(spec).encode())
    require(result.get("clicked") is True, "Composer click unconfirmed")
    time.sleep(0.16)
    fresh = stable(app)
    focused = verified(fresh)
    require(focused.get("focused") and frame(app)["ref"] == window["ref"],
            "Could not verify field")
    return fresh, focused


def edit_control(op, app, w, args, *, draft_text=None):
    d = stable(app)
    n = widget(d, args[1])
    if op == "read":
        result = {
            k: n[k]
            for k in ("label", "role", "url", "focused", "selected", "search", "level")
            if k in n
        }
        if n.get("rect"):
            x, y, b, h = n["rect"]
            result["center"] = [
                round(x + b / 2 - w["rect"][0]),
                round(y + h / 2 - w["rect"][1]),
            ]
        return result
    if op == "select":
        require(n["role"] in ("Row", "Cell", "Tab", "RadioButton"), "Not selectable")
        require(
            ax(d["pid"], n["id"], n["label"], n["role"], "select").get("status") == 0,
            "Failed selection",
        )
        return {"selected": True}
    require(n["role"] in ("TextArea", "TextField", "ComboBox"), "Not editable")
    if op in ("draft", "send"):
        bound(d, args[2], n)
    if op == "send":
        require(
            len(args) == 4 and args[3] == "--user-authorized",
            "Explicit send authorization required",
        )
        s = editable(True)
        require(
            n.get("focused")
            and not n.get("search")
            and not re.search(r"search|بحث", n["label"], re.I),
            "Composer not focused",
        )
        require(s == n.get("content", "") and s.strip(), "Exact draft mismatch")
        now = stable(app)
        current = widget(now, args[1])
        bound(now, args[2], current)
        require(current.get("focused") and current.get("content") == s, "Composer changed")
        require(
            "\n" not in s or current["role"] == "TextArea", "Multiline requires a text area"
        )
        import fcntl

        with (root / "dotpilot-send.lock").open("a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            key = hashlib.sha256(json.dumps([app, args[2], s]).encode()).hexdigest()
            lock.seek(0)
            require(
                not any(
                    line.split()[-1:] == [key] and time.time() - float(line.split()[0]) < 180
                    for line in lock
                    if len(line.split()) == 2
                ),
                "Duplicate blocked. Inspect delivery first.",
            )
            lock.seek(0)
            recent = [
                line
                for line in lock
                if len(line.split()) == 2 and time.time() - float(line.split()[0]) < 180
            ]
            lock.seek(0)
            lock.truncate()
            lock.writelines(recent)
            lock.write(str(time.time()) + " " + key + chr(10))
            lock.flush()
            result = native(app, w, "key", "return")
            time.sleep(0.36)
            result["delivery"] = "unverified; inspect conversation; do not resend"
            if result["front"] == clean(d["app"]):
                observed = stable(app)
                result["composer_cleared"] = any(
                    x["role"] == n["role"] and not x.get("content") and x.get("focused")
                    for x in observed["nodes"]
                )
            return result
    require(
        ax(d["pid"], n["id"], n["label"], n["role"], "focus").get("status") == 0, "Focus failed"
    )
    time.sleep(0.16)
    after = stable(app)
    f = next(
        (
            x
            for x in after["nodes"]
            if x["id"] == n["id"] and x.get("focused") and x["role"] == n["role"]
        ),
        None,
    )
    if f is None and op == "draft" and app == "WhatsApp":
        after, f = recover_composer(app, w, n, after, args[2])
    require(f, "Could not verify field")
    if op == "focus":
        return row(after, f)
    if op == "draft":
        bound(after, args[2], f)
        require(
            not f.get("search") and not re.search(r"search|بحث", f["label"], re.I),
            "Search field",
        )
    require(not f.get("content"), "Existing text: not overwriting")
    s = draft_text if op == "draft" and draft_text is not None else editable(op == "draft")
    if op == "draft":
        current = stable(app)
        fresh = widget(current, row(after, f)[0])
        bound(current, args[2], fresh)
        require(fresh.get("focused") and not fresh.get("content"), "Composer changed")
        require("\n" not in s or fresh["role"] == "TextArea", "Multiline requires a text area")
    native(app, w, "type", data=s.encode())
    out = stable(app)
    actual = next((x for x in out["nodes"] if x.get("focused") and x["id"] == f["id"]), {})
    if op == "draft":
        bound(out, args[2], actual)
    require(actual.get("content") == s, "Text not verified; inspect before retrying")
    return dict(typed=True, verified=True, token=row(out, actual)[0], submitted=False)
