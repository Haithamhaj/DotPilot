"""Locate chat rows and search fields in verified windows."""

import json
import time
import subprocess
from pathlib import Path
from dotpilot.runtime import driver
from dotpilot.desktop import frame, invoke, norm, require, row, stable, widget
from dotpilot.messaging import verify_target

navhit = str(Path(driver).with_name("navigation"))


def navigation(op, app, token, expected=""):
    require(app == "WhatsApp", "WhatsApp navigation only")
    d = stable(app)

    def inspect(z, prior=0):
        cp = subprocess.run(
            [navhit, str(z["pid"]), "inspect", str(prior)], capture_output=True, timeout=6
        )
        require(cp.returncode == 0, "Window inspection failed")
        win = json.loads(cp.stdout)
        require("id" in win, win.get("error", "No focused AX window"))
        for i in z["nodes"]:
            if i["role"] == "Window" and i["parent"] == -1 and i.get("rect"):
                require(i["rect"] == win["rect"], "Window geometry mismatch")
        return win

    rootwin = inspect(d)
    x, y, w, h = rootwin["rect"]
    new = {"new chat", "دردشة جديدة", "محادثة جديدة"}

    def is_picker(z, win):
        if norm(win["label"]):
            return norm(win["label"]) in new
        a, b, c, e = win["rect"]
        headers = [
            i
            for i in z["nodes"]
            if i["role"] in ("Heading", "StaticText")
            and norm(i["label"]) in new
            and i.get("rect")
            and a <= i["rect"][0] < a + c
            and b <= i["rect"][1] < b + min(100, e * 0.3)
        ]
        return len(headers) == 1

    def pack(r):
        return ",".join(map(str, r))

    def tap(n, px, py, label):
        require(frame(app)["pid"] == d["pid"], "App changed")
        cp = subprocess.run(
            [
                navhit,
                str(d["pid"]),
                pack(rootwin["rect"]),
                rootwin["label"],
                str(px),
                str(py),
                "AX" + n["role"],
                pack(n["rect"]),
                label,
                str(rootwin["id"]),
            ],
            capture_output=True,
            timeout=6,
        )
        require(cp.returncode == 0, "Navigation helper failed")
        obj = json.loads(cp.stdout)
        require(obj.get("performed") == "click", obj.get("error", "No click"))
        return obj["id"]

    def fresh():
        z = stable(app)
        require(z["pid"] == d["pid"], "Application changed")
        return z

    n = widget(d, token)
    if op == "chatrow":
        require(is_picker(d, rootwin), "New chat picker not verified")
        require(n["role"] == "Button", "Expected a contact button")
        require(norm(expected), "Contact name required")
        require(norm(n["label"]) == norm(expected), "Contact name mismatch")
        require(
            norm(expected)
            not in {
                "new contact",
                "new group",
                "new community",
                "جهة اتصال جديدة",
                "مجموعة جديدة",
                "مجتمع جديد",
            },
            "Not a contact",
        )
        require(
            sum(
                i["role"] == "Button" and norm(i["label"]) == norm(expected) for i in d["nodes"]
            )
            == 1,
            "Ambiguous name",
        )
        g = next(
            (i for i in d["nodes"] if i["id"] == n["parent"] and i["role"] == "Group"), None
        )
        require(g and g.get("rect") and n.get("rect"), "Expected a contact group")
        a, b, c, e = g["rect"]
        u, v, l, k = n["rect"]
        require(
            22 <= e <= 125
            and a >= x
            and a + c <= x + w
            and b >= y
            and b + e <= y + h
            and a <= u + l / 2 < a + c
            and b <= v + k / 2 < b + e,
            "Unexpected contact geometry",
        )
        left, right = u - a, a + c - u - l
        require(max(left, right) >= 12, "No distinct row surface")
        px = a + 8 if left >= right else a + c - 8
        ident = tap(g, px, b + e // 2, n["label"])
        reason = "New chat still visible"
        for delay in (0.2, 0.45, 0.8):
            time.sleep(delay)
            z = fresh()
            f = frame(app)
            live = inspect(z, ident)
            if live["priorVisible"] or live["id"] == ident or is_picker(z, live):
                continue
            panes = invoke("native", "panes", f["id"])["windows"]
            if any(norm(i["title"]) in new for i in panes) or any(
                i["role"] in ("Window", "Sheet") and norm(i["label"]) in new for i in z["nodes"]
            ):
                continue
            try:
                verify_target(z, expected)
            except ValueError as err:
                reason = str(err)
                continue
            return dict(
                performed="click", verified=True, new_chat_closed=True, active_title=True
            )
        raise ValueError("Click performed, navigation unverified: " + reason)
    require(not is_picker(d, rootwin), "Close contact picker first")
    panels = [
        i
        for i in d["nodes"]
        if i["role"] == "Group"
        and norm(i["label"]).startswith(("messages in chat with ", "الرسائل في الدردشة مع "))
        and i.get("rect")
    ]
    require(len(panels) == 1, "Cannot locate sidebar boundary")
    edge = panels[0]["rect"][0]

    def sidebar(i):
        if not i.get("rect"):
            return False
        a, b, c, e = i["rect"]
        return x <= a and a + c <= edge and y <= b < y + min(215, h * 0.4) and e > 0 and c > 0

    require(
        sidebar(n) and norm(n["label"]) in ("search", "بحث", "search chats", "بحث في الدردشات"),
        "Not a sidebar search control",
    )
    require(expected in ("", "menu"), "Unsupported search route")
    clicked = n["role"] == "StaticText" or expected == "menu"
    if expected == "menu":
        require(n["role"] in ("StaticText", "TextField"), "Invalid sidebar control")
        cp = subprocess.run(
            [navhit, str(d["pid"]), "globalSearch", str(rootwin["id"])],
            capture_output=True,
            timeout=6,
        )
        require(cp.returncode == 0, "Menu inspection failed")
        result = json.loads(cp.stdout)
        require(result.get("performed") == "menu", result.get("error", "Menu action failed"))
    elif clicked:
        a, b, c, e = n["rect"]
        tap(n, a + c // 2, b + e // 2, n["label"])
    else:
        require(n["role"] == "TextField", "Unsupported search role")
    reason = "No editable sidebar field"
    for delay in (0.18, 0.45, 0.7):
        time.sleep(delay)
        z = fresh()
        live = inspect(z)
        require(all(live[k] == rootwin[k] for k in ("id", "rect", "label")), "Window changed")
        current = [
            i
            for i in z["nodes"]
            if i["role"] == "Group"
            and norm(i["label"]).startswith(
                ("messages in chat with ", "الرسائل في الدردشة مع ")
            )
            and i.get("rect")
        ]
        require(len(current) == 1 and current[0]["rect"][0] == edge, "Sidebar boundary changed")
        if clicked and not live.get("emptyField"):
            reason = "No focused writable empty field (" + live.get("role", "unknown") + ")"
            continue
        fields = [
            i
            for i in z["nodes"]
            if i["role"] == "TextField"
            and sidebar(i)
            and i.get("value") == ""
            and (
                i.get("search")
                or norm(i["label"]) in ("search", "بحث", "search chats", "بحث في الدردشات")
            )
            and (not clicked or i["rect"] == live.get("emptyField"))
        ]
        if len(fields) == 1:
            return dict(
                verified=True,
                performed="menu" if expected == "menu" else "click" if clicked else "inspect",
                search_token=row(z, fields[0])[0],
            )
        reason = "No unique sidebar search token matching focus"
    raise ValueError(reason + ". Do not type.")
