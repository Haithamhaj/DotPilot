"""Discover apps and verify foreground windows and accessibility controls."""

import os
import sys
import json
import time
import hashlib
import struct
import uuid
import re
import subprocess
import unicodedata
from pathlib import Path
from functools import lru_cache
from dotpilot.runtime import driver, root


def clean(s):
    return "".join(c for c in s if unicodedata.category(c) != "Cf").strip()


def norm(s):
    return " ".join(clean(s).casefold().split())


@lru_cache(maxsize=1)
def inventory():
    d = {}
    for base in [
        "/Applications",
        "/System/Applications",
        "/System/Applications/Utilities",
        os.path.expanduser("~/Applications"),
    ]:
        if os.path.isdir(base):
            for n in sorted(os.listdir(base)):
                if n.endswith(".app") and not n.startswith("."):
                    d.setdefault(n[:-4], os.path.join(base, n))
    # Workspace catches active apps in nested folders and Finder outside Applications.
    try:
        paths = invoke("inventory")["paths"]
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        paths = []
    for candidate in paths:
        path = Path(candidate).resolve()
        if str(path) == "/System/Library/CoreServices/Finder.app":
            d["Finder"] = str(path)
        elif (
            path.suffix == ".app"
            and not path.name.startswith(".")
            and any(
                path.is_relative_to(b)
                for b in ("/Applications", "/System/Applications", Path.home() / "Applications")
            )
            and not any(x.endswith(".app") for x in path.parent.parts)
        ):
            d.setdefault(path.stem, str(path))
    return d


def short(n):
    return clean(n["label"]).split("Double tap")[0].strip()[:95]


def apps():
    return {
        k: v
        for k, v in inventory().items()
        if not re.search(
            (
                r"(?i)^(?:warp(?:preview)?|ghostty|kitty|alacritty|wezterm)$|"
                r"terminal|iterm|script editor|automation|automator|shortcuts|password|"
                r"keychain|securityagent|system settings|console|disk utility|installer|"
                r"wallet|authenticator|1password|remote desktop|anydesk|teamviewer|uninstall|"
                r"keypass|bitwarden|keepass|sudo|migration assistant|activity monitor"
            ),
            k,
        )
    }


def front():
    return ax("status", "front")


def same(d, path):
    return os.path.realpath(d.get("bundle", "")) == os.path.realpath(path)


def launch(app, paths):
    path = paths[app]
    d = front()
    if not same(d, path):
        subprocess.run(["/usr/bin/open", path], check=True, timeout=10)
        for _ in range(15):
            time.sleep(0.35)
            d = front()
            if same(d, path):
                break
        time.sleep(0.55)
    if not same(d, path):
        return None
    result = ax()
    return result if result.get("pid") == d.get("pid") else None


def require(x, msg):
    if not x:
        raise ValueError(msg)


def snapshot():
    d = ax()
    require(d.get("pid"), d.get("error", "No local access"))
    return d


def stable(app):
    f = front()
    require(app in apps() and same(f, apps()[app]), "Expected app is not in front")
    d = snapshot()
    require(f["pid"] == d["pid"], "Focus changed")
    return d


def row(d, n):
    key = json.dumps([d["pid"], n], sort_keys=True).encode()
    return [
        str(n["id"]) + "-" + hashlib.sha256(key).hexdigest()[:12],
        n["role"],
        short(n),
        [x for x in ("search", "press", "selected", "focused") if n.get(x)],
    ]


CHAT_IDS = {"net.whatsapp.whatsapp", "net.whatsapp.whatsappdesktop", "com.apple.mobilesms", "com.apple.ichat"}


def guard_input(app, state, op, key=None):
    if norm(app) not in {"messages", "whatsapp", "الرسائل"} and norm(state.get("bundle_id", "")) not in CHAT_IDS:
        return
    if op == "key" and key in {"cmd+c", "cmd+f", "escape", "up", "down", "pageup", "pagedown"}:
        return
    require(op not in {"click", "double", "right", "type", "write", "navigate", "key", "drag"},
            "Use verified chat navigation, search, draft or send")


def basic(op, *args, return_state=False):
    if op == "probe":
        f = front()
        require(f.get("pid"), "Mac accessibility access unavailable")
        return dict(
            front=clean(f["app"]),
            at_login_window=clean(f["app"]).casefold() == "loginwindow",
            found=len(apps()),
            navigator=True,
        )
    if op == "apps":
        return sorted(apps())
    if op == "open":
        (app,) = args
        require(app in apps(), "Unknown or excluded application")
        d = launch(app, apps())
        require(d, "Launch not verified")
        return dict(active=clean(d["app"]), controls=len(d["nodes"]))
    app = args[0]
    d = stable(app)
    if op == "list":
        needle = norm(args[1]) if len(args) > 1 else ""
        return [
            row(d, n)
            for n in d["nodes"]
            if needle in norm(n["label"])
            and (short(n) or n.get("search") or n["role"] == "ScrollArea")
        ][:65]
    if op == "dismiss":
        return ax("dismiss", d["pid"])
    token = args[1]
    n = next((n for n in d["nodes"] if row(d, n)[0] == token), None)
    require(n, "Stale control. List again.")
    label = short(n)
    if op == "read":
        return {k: n[k] for k in ["role", "label", "url", "selected"] if k in n}
    if op == "press":
        if n["role"] not in ("Row", "Tab", "RadioButton"):
            guard_input(app, d, "click")
        require(
            n.get("press")
            and label
            and n["role"]
            in (
                "Button",
                "MenuButton",
                "Row",
                "RadioButton",
                "PopUpButton",
                "Tab",
                "StaticText",
            ),
            "Not a navigation control",
        )
        risk = (
            r"\b(send|share|call|video|pay|confirm|delete|remove|publish|save|post|allow|"
            r"install|buy|submit|download|upload|record|invite|subscribe|forward|paste|"
            r"erase|print|grant|accept|sign|join|block|report|ارسال|إرسال|حذف|اتصال|"
            r"مشاركة|شراء|دفع|تأكيد|موافق|سماح|حفظ|نشر|تنزيل|تسجيل)\b"
        )
        require(
            norm(label) in ("share media", "مشاركة الوسائط")
            or not re.search(risk, label, re.I),
            "Review required; navigation only",
        )
        action = ["press"]
    elif op == "search":
        q = args[2]
        require(
            n["role"] == "TextField"
            and (n.get("search") or re.search("search|بحث", label, re.I))
            and not n.get("value")
            and q.isprintable()
            and 0 < len(q) <= 80,
            "Expected empty search field",
        )
        action = ["search", q]
    elif op == "scroll":
        require(
            n["role"] == "ScrollArea" and args[2] in ("up", "down"),
            "Use a scroll area and up/down",
        )
        action = ["scroll", args[2]]
    else:
        raise ValueError("Unsupported operation")
    result = ax(d["pid"], n["id"], n["label"], n["role"], *action)
    require(result.get("status") == 0, "Action rejected or window changed")
    time.sleep(0.21 if return_state else 0.6)
    after = stable(app)
    if return_state:
        return after
    return dict(
        performed=op,
        verified=False,
        changed=d["nodes"] != after["nodes"],
        verify="Inspect the result with list",
    )


def invoke(*args, data=b"", timeout=18):
    cp = subprocess.run(
        [driver, *map(str, args)],
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    require(cp.returncode == 0, "Driver failed; check permissions")
    r = json.loads(cp.stdout)
    require("error" not in r, r.get("error", "Unknown"))
    return r


def ax(*args):
    return invoke(*args)


def frame(app):
    f = front()
    require(app in apps() and same(f, apps()[app]), "Expected application is not frontmost")
    w = invoke("native", "frame")
    require(w["pid"] == f["pid"], "Focus changed")
    w["bundle_id"] = f.get("bundle_id", "")
    w["ref"] = hashlib.sha256(json.dumps([w["id"], w["rect"], w["pid"]]).encode()).hexdigest()[
        :14
    ]
    return w


def capture(app, w, op):
    require(w.get("focus") != "Secure", "Secure input")
    loc = root / "dotpilot-views"
    loc.mkdir(exist_ok=True, mode=0o700)
    for old in loc.glob("view-*.png"):
        if time.time() - old.stat().st_mtime > 180:
            old.unlink(missing_ok=True)
    path = loc / ("view-" + uuid.uuid4().hex + ".png")
    keep = False
    try:
        subprocess.run(
            ["/usr/sbin/screencapture", "-x", "-o", "-l" + str(w["id"]), str(path)],
            check=True,
            timeout=7,
            stderr=subprocess.DEVNULL,
        )
        require(frame(app)["ref"] == w["ref"], "Window changed during capture")
        path.chmod(0o600)
        width, height = w["rect"][2:]
        with path.open("rb") as f:
            pw, ph = struct.unpack(">II", f.read(24)[16:24])
        res = dict(
            ref=w["ref"],
            window_points=[width, height],
            image_pixels=[pw, ph],
            origin="top left; use window points",
        )
        if op == "capture-test":
            return dict(captured=pw > 0 and ph > 0, bytes=path.stat().st_size, saved=False)
        if op == "shot":
            subprocess.Popen(
                ["/bin/sh", "-c", 'sleep 180; /bin/rm -f -- "$1"', "expire", str(path)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            keep = True
            return dict(**res, image=str(path), expires_seconds=180)
        x = invoke("native", "ocr", path, timeout=35)
        return dict(
            **res,
            lines=[
                [t, round(width * u), round(height * v), round(c, 2)]
                for t, u, v, c in x["lines"]
            ]
        )
    finally:
        if not keep:
            path.unlink(missing_ok=True)


def widget(d, k):
    n = next((n for n in d["nodes"] if row(d, n)[0] == k), None)
    require(n, "Stale control. List again.")
    return n


def native(app, w, op, *args, data=b""):
    require(frame(app)["ref"] == w["ref"], "Window changed")
    result = invoke("native", op, w["id"], *args, data=data)
    time.sleep(0.21)
    result["front"] = clean(front().get("app", ""))
    return result


def editable(multiline=False):
    s = sys.stdin.buffer.read(48001).decode("utf-8", "strict")
    require(
        0 < len(s) <= 12000
        and not any(
            (ord(c) < 32 and not (multiline and c == "\n"))
            or c in "\u2028\u2029"
            or 127 <= ord(c) <= 159
            for c in s
        ),
        "Use UTF-8 without controls; LF only in draft/send",
    )
    if multiline:
        require(s.strip(), "Empty message")
    return s
