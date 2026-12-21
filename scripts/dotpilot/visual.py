"""Visual observations and verified coordinate navigation."""

import os
import sys
import json
import time
import hashlib
import tempfile
import struct
import uuid
import re
import subprocess
from pathlib import Path
from dotpilot.runtime import driver, root
from dotpilot.desktop import apps, front, guard_input, invoke, norm, require, same

visual = str(Path(driver).with_name("visual"))


def vcall(pid, *args):
    cp = subprocess.run([visual, str(pid), *map(str, args)], capture_output=True, timeout=8)
    require(cp.returncode == 0, "Visual helper unavailable")
    result = json.loads(cp.stdout)
    require("error" not in result, result.get("error", "Visual failure"))
    return result


def visual_nav(app, *args):
    import fcntl

    loc = root / "dotpilot-views"
    loc.mkdir(exist_ok=True, mode=0o700)
    with (loc / "navigation.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Visual operation in progress. Wait for its result")
        return visual_locked(app, *args)


def visual_locked(app, *args):
    f = front()
    require(app in apps() and same(f, apps()[app]), "Expected app is not in front")
    if args:
        guard_input(app, f, "navigate")
    pid = f["pid"]
    loc = root / "dotpilot-views"
    loc.mkdir(exist_ok=True, mode=0o700)

    def view():
        return vcall(pid, "view")

    epoch = loc / "epoch"

    def rotate():
        with tempfile.NamedTemporaryFile(dir=loc, delete=False) as t:
            t.write(uuid.uuid4().bytes)
        os.replace(t.name, epoch)

    if not epoch.exists():
        rotate()

    def key(w):
        return hashlib.sha256(
            b"v43" + epoch.read_bytes() + json.dumps(w, sort_keys=True).encode()
        ).hexdigest()[:16]

    def snap(w, path):
        meta = vcall(pid, "capture", w["id"], ",".join(map(str, w["rect"])), path)
        with path.open("rb") as fh:
            dims = list(struct.unpack(">II", fh.read(24)[16:24]))
        require(
            meta["id"] == w["id"]
            and dims == meta["pixels"]
            and all(
                abs(px - pt * meta["scale"]) <= 0.51 for px, pt in zip(dims, w["rect"][2:])
            ),
            "Capture mismatch. Do not click",
        )
        path.chmod(0o600)
        require(view() == w, "Window changed during capture")

    def observe(w):
        ref = key(w) + "-" + uuid.uuid4().hex
        path = loc / ("visual-" + ref + ".png")
        try:
            snap(w, path)
            subprocess.Popen(
                ["/bin/sh", "-c", 'sleep 120; /bin/rm -f -- "$1"', "expire", str(path)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            with path.open("rb") as fh:
                pw, ph = struct.unpack(">II", fh.read(24)[16:24])
            width, height = w["rect"][2:]
            result = dict(
                ref=ref,
                image=str(path),
                window_id=w["id"],
                geometry_verified=True,
                origin="top left, window points; OCR already converted",
                window_points=[width, height],
                image_pixels=[pw, ph],
                expires_seconds=120,
            )
            try:
                o = invoke("native", "ocr", path, timeout=20)
                result["lines"] = [
                    [t, round(width * u), round(height * v), round(c, 2)]
                    for t, u, v, c in o["lines"]
                ]
            except Exception:
                result["ocr_unavailable"] = True
            return result
        except Exception:
            path.unlink(missing_ok=True)
            raise

    w = view()
    if not args:
        return observe(w)
    ref, x, y, *extra = args
    expected = extra[0] if extra else None
    if expected is not None:
        require(
            expected.strip() and expected.isprintable() and len(expected) <= 95,
            "Short non-sensitive UI label required",
        )
    before = None
    require(
        re.fullmatch("[0-9a-f]{16}-[0-9a-f]{32}", ref) and ref.startswith(key(w) + "-"),
        "Earlier navigation or different window. Look again",
    )
    path = loc / ("visual-" + ref + ".png")
    require(path.is_file() and time.time() - path.stat().st_mtime < 120, "Expired or used view")
    with tempfile.TemporaryDirectory(dir=loc) as tmp:
        old = Path(tmp) / "old.png"
        path.rename(old)
        fresh = Path(tmp) / "fresh.png"
        if expected:
            previous = invoke("native", "ocr", old, timeout=20)
            before = any(norm(t) == norm(expected) for t, *_ in previous["lines"])
        snap(w, fresh)
        # Retire all older visual refs even if the click outcome becomes uncertain.
        rotate()
        result = vcall(
            pid, "navigate", w["id"], ",".join(map(str, w["rect"])), int(x), int(y), old, fresh
        )
    result["verified"] = False
    time.sleep(0.5)
    try:
        after = view()
        result["window_changed"] = after != w
        result["after"] = observe(after)
        result["label_evidence"] = transition(before, result["after"], expected)
        result["verified"] = result["label_evidence"] == "appeared"
    except Exception:
        result["warning"] = (
            "Click performed. No follow-up view. Inspect before any further action."
        )
    return result


def locate(app):
    q = norm(sys.stdin.buffer.read(1024).decode("utf8"))
    require(0 < len(q) <= 95 and q.isprintable(), "One short UI label required")
    pic = visual_nav(app)
    try:
        require(
            pic.get("geometry_verified") and not pic.get("ocr_unavailable"), "No reliable OCR"
        )
        matches = [
            dict(x=x, y=y, confidence=c)
            for label, x, y, c in pic.get("lines", [])
            if norm(label) == q
        ]
        reason = (
            "missing"
            if not matches
            else (
                "ambiguous"
                if len(matches) > 1
                else "low_confidence" if matches[0]["confidence"] < 0.85 else "unique"
            )
        )
        out = dict(
            scope="window_ocr",
            verified=False,
            match=reason,
            count=len(matches),
            candidates=matches[:12],
            truncated=len(matches) > 12,
        )
        if reason == "unique":
            out["ref"] = pic["ref"]
        return out
    finally:
        if "out" not in locals() or "ref" not in out:
            Path(pic["image"]).unlink(missing_ok=True)


def nav_reason(msg):
    return {
        "Target pixels changed. Look again": "target_changed",
        "Earlier navigation or different window. Look again": "stale_view",
        "Expired or used view": "expired_view",
        "Window changed or point covered": "target_covered_or_changed",
        "Wrong app or protected target": "owner_or_protection",
        "Sensitive control": "sensitive_control",
        "Cancelled": "cancelled",
        "Expected app is not in front": "focus_lost",
    }.get(msg, "inspection_failed")


def transition(before, after, expected):
    if expected is None:
        return "not_requested"
    if before is None or after.get("ocr_unavailable"):
        return "unavailable"
    matches = [c for label, x, y, c in after.get("lines", []) if norm(label) == norm(expected)]
    if before:
        return "already_visible"
    if not matches:
        return "missing"
    return "appeared" if len(matches) == 1 and matches[0] >= 0.85 else "ambiguous"
