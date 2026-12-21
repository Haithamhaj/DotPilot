# Invoked by scripts/lab
import json
import os
import secrets
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

os.umask(0o077)
m = Path(__file__).resolve().with_name("pilot.py")
base = m.parent.parent / "lab"
paths = {s: str(base / (s + ".app")) for s in ["DotPilotSource", "DotPilotInbox"]}
# Configure the disposable lab before importing the command modules.
sys.path.insert(0, str(m.parent))
from dotpilot import runtime

runtime.root = base
from dotpilot import desktop

desktop.inventory = lambda: paths
import pilot

g = vars(pilot)
op, *args = sys.argv[1:]
challenge = base / "challenge"
result = base / "result"


def running():
    for name, path in paths.items():
        for line in subprocess.check_output(
            ["/bin/ps", "-axo", "pid=,comm="], text=True
        ).splitlines():
            v = line.split(None, 1)
            if len(v) == 2 and v[1] == path + "/Contents/MacOS/" + name:
                yield int(v[0])


def go():
    if op == "start":
        if list(running()):
            raise ValueError("Finish previous lab first")
        result.unlink(missing_ok=True)
        challenge.write_text("LAB-" + str(secrets.randbelow(900000) + 100000))
        return {"apps": list(paths), "expiry_seconds": 600}
    if op == "finish":
        for pid in running():
            os.kill(pid, signal.SIGTERM)
        return {"closed": True}
    if not challenge.exists():
        raise ValueError("Run lab start first")
    if op == "grade":
        score = result.read_text() if result.exists() else ""
        return {"passed": score == "Y", "attempts": len(score), "exact": score.count("Y")}
    if time.time() - challenge.stat().st_mtime > 600:
        raise ValueError("Expired")
    if op == "observe":
        if (
            len(args) != 2
            or args[0] != "DotPilotSource"
            or not args[1].isdigit()
            or not 1 <= int(args[1]) <= 60
        ):
            raise ValueError("observe DotPilotSource SECONDS")
        g["main"]("open", args[0])
        return g["main"]("watch", args[0], "change", args[1])
    if op == "submit":
        if args != ["DotPilotInbox", "--user-authorized"]:
            raise ValueError("Lab authorization required")
        if result.exists():
            raise ValueError("Attempt already recorded")
        import io

        text = g["editable"](True)
        who = args[0]
        win = g["frame"](who)["ref"]
        state = g["stable"](who)
        fields = [
            x
            for x in state["nodes"]
            if x["role"] == "TextArea" and x.get("focused") and not x.get("search")
        ]
        if len(fields) != 1:
            raise ValueError("Missing unique focused mock editor")
        field = fields[0]
        g["bound"](state, who, field)
        if field.get("content"):
            raise ValueError("Existing draft, stop")
        if g["frame"](who)["ref"] != win:
            raise ValueError("Focus changed")

        def exact(*a):
            sys.stdin = io.TextIOWrapper(io.BytesIO(text.encode()))
            if g["frame"](who)["ref"] != win:
                raise ValueError("Focus changed")
            return g["main"](*a)

        draft = exact("draft", who, g["row"](state, field)[0], who)
        exact("checkdraft", who, draft["token"], who)
        if result.exists():
            raise ValueError("Unexpected previous delivery")
        exact("send", who, draft["token"], who, "--user-authorized")
        score = result.read_text() if result.exists() else ""
        if score != "Y":
            raise ValueError("Delivery unconfirmed. Do not retry")
        return dict(exact_draft=True, received=True, attempts=len(score))
    if (
        not args
        or args[0] not in paths
        or op
        not in (
            "open",
            "look",
            "list",
            "read",
            "draft",
            "checkdraft",
            "send",
            "watch",
            "focus",
            "navigate",
            "frame",
        )
    ):
        raise ValueError("Lab only")
    if op in ("send", "draft", "checkdraft") and (
        args[0] != "DotPilotInbox" or args[2] != "DotPilotInbox"
    ):
        raise ValueError("Lab recipient only")
    return g["main"](op, *args)


def exercise():
    if (
        len(args) != 1
        or not args[0].isascii()
        or not args[0].isdigit()
        or not 1 <= int(args[0]) <= 60
    ):
        raise ValueError("live SECONDS 1-60")

    def step(*a):
        proc = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).resolve()), *a],
            capture_output=True,
            stdin=subprocess.DEVNULL,
        )
        r = json.loads(proc.stdout)
        if proc.returncode or not r["ok"]:
            raise ValueError(r["result"])
        return r

    begin = step("start")
    try:
        obs = step("observe", "DotPilotSource", args[0])
        grade = step("grade")
    finally:
        end = step("finish")
    deadline = time.monotonic() + 2
    while list(running()) and time.monotonic() < deadline:
        time.sleep(0.1)
    if list(running()):
        raise ValueError("Lab close unconfirmed")
    return dict(
        observation=obs["result"],
        attempts=grade["result"]["attempts"],
        closed=True,
        receipts=[r["receipt"] for r in (begin, obs, grade, end)],
    )


started = time.monotonic()
try:
    out = exercise() if op == "live" else go()
    ok = True
except Exception as e:
    out = str(e)
    ok = False
event = dict(
    elapsed_ms=round((time.monotonic() - started) * 1000),
    receipt="LAB-" + uuid.uuid4().hex[:12],
    time=time.time(),
    op=op if op.isalpha() else "unknown",
    ok=ok,
)
if ok and op == "live":
    obs = out["observation"]
    event.update(
        event=obs.get("event"),
        frames=obs.get("frames"),
        matched=obs.get("matched"),
        closed=out["closed"],
    )
if not ok:
    event["reason"] = next(
        (
            reason
            for reason in (
                "Launch not verified",
                "Stream failed",
                "Capture unavailable",
                "Stale control",
                "Exact draft mismatch",
                "Explicit send authorization",
                "Duplicate blocked",
                "Focus changed",
                "Existing draft",
                "Delivery unconfirmed",
                "Composer changed",
                "Window changed",
                "Lab recipient",
                "Attempt already recorded",
            )
            if out.startswith(reason)
        ),
        "unclassified",
    )
with (base / "events.jsonl").open("a") as fp:
    print(json.dumps(event), file=fp)
print(json.dumps(dict(**event, result=out), ensure_ascii=False))
sys.exit(int(not ok))
