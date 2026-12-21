"""Dispatch commands tied to the current foreground window."""

from dotpilot.desktop import (
    capture,
    editable,
    frame,
    guard_input,
    invoke,
    native,
    norm,
    require,
    row,
    short,
    stable,
)
from dotpilot.messaging import edit_control, verify_target


def foreground(op, args):
    app = args[0]
    w = frame(app)
    guard_input(app, w, op, args[2] if op == "key" and len(args) == 3 else None)
    if op == "target":
        d = stable(app)
        box = verify_target(d, args[1])
        require(box is not None, "No verified composer")
        return dict(
            verified=True,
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
