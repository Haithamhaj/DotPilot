"""Pure checks using a synthetic accessibility tree. No keys or messages sent."""

import io
import runpy
import sys

pilot = runpy.run_path(sys.argv[1])


def refuses(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("Expected refusal")


refuses(pilot["main"], "background-tab", "Calculator", "7")
refuses(pilot["main"], "background-tab", "Clock", "Start")
refuses(pilot["main"], "background", "Terminal", "Button")
print("PASS background app and tab restrictions")

area = dict(
    role="Group", label="Messages in chat with Example", parent=1, rect=[0, 0, 600, 600]
)
title = dict(role="Button", label="Example", parent=1, rect=[10, 10, 100, 30])
field = dict(role="TextArea", label="", parent=1, rect=[10, 500, 500, 70])
tree = dict(app="WhatsApp", bundle_id="net.whatsapp.WhatsApp", nodes=[area, title, field])
assert pilot["verify_target"](tree, "Example") == field
refuses(pilot["verify_target"], tree, "Other")
refuses(pilot["bound"], tree, "Example", dict(field, parent=2))
tree["nodes"].append(area.copy())
refuses(pilot["verify_target"], tree, "Example")
text = "Hello\n\nالتوقيع"
sys.stdin = io.TextIOWrapper(io.BytesIO(text.encode()))
assert pilot["editable"](True) == text
sys.stdin = io.TextIOWrapper(io.BytesIO(text.encode()))
refuses(pilot["editable"], False)
# Exercise the real send gate with a fake native key handler and isolated lock.
from unittest.mock import patch
from dotpilot import messaging
import tempfile
from pathlib import Path


def test_submission():
    composer = dict(field, focused=True, content=text)
    state = dict(app="WhatsApp", bundle_id="net.whatsapp.WhatsApp", nodes=[area, title, composer])
    request = ("WhatsApp", "fixture", "Example", "--user-authorized")

    def submit(args):
        return messaging.edit_control("send", "WhatsApp", {}, args)

    with tempfile.TemporaryDirectory() as tmp, patch.object(
        messaging, "root", Path(tmp)
    ), patch.object(messaging, "widget", return_value=composer), patch.object(
        messaging, "stable", return_value=state
    ), patch.object(
        messaging, "editable", return_value=text
    ), patch.object(
        messaging, "native", return_value={"front": "Fixture"}
    ) as key:
        refuses(submit, request[:-1])
        refuses(submit, ("WhatsApp", "fixture", "Other", "--user-authorized"))
        composer["focused"] = False
        refuses(submit, request)
        composer.update(focused=True, content="Different")
        refuses(submit, request)
        key.assert_not_called()
        composer["content"] = text
        assert submit(request)["delivery"].startswith("unverified")
        refuses(submit, request)
        key.assert_called_once()


test_submission()
print("PASS fixture recipient, composer, ambiguity and multiline checks")

import datetime, json, subprocess
from pathlib import Path

sidebar = Path(sys.argv[1]).with_name("sidebar")
assert json.loads(subprocess.check_output([sidebar, "--self-test"]))["passed"]
hint = pilot["date_hint"]
now = datetime.datetime.fromisoformat("2026-12-21T01:30:00+03:00")
assert hint({"dateLabel": "Today at 11:35 AM"}, now)["reason"] == "future_or_stale_label"
assert hint({"dateLabel": "Yesterday, 11:35 AM"}, now)["date"] == "2026-12-20"
assert hint({"dateLabel": "أمس، ١١:٣٥ ص"}, now)["time"] == "11:35:00"
assert not hint({"dateLabel": "Today"}, now)["verified"]
assert hint({"dateEpoch": now.timestamp() - 3600}, now)["verified"]
assert hint({}, now)["reason"] == "no_attached_date"
assert pilot["search_reason"]("different existing query") == "occupied"
assert pilot["search_reason"]("secret input") == "unclassified"
print("PASS sidebar reuse, refusal, redaction and relative dates")

# Offline flow with two synthetic applications. The first lacks the requested label.
flow = pilot["flow"]
api = dict(pilot)
api.update(
    apps=lambda: {"First": "First", "Second": "Second"},
    frame=lambda app: {"id": 1, "ref": app},
    front=lambda: {},
    same=lambda *a: True,
    stable=lambda app: {
        "nodes": [] if app == "First" else [{"label": "found", "id": 1, "role": "Button"}]
    },
    main=lambda *a: {"geometry_verified": True, "window_id": 1, "image": "unused", "lines": []},
)
plan = [
    dict(app=a, kind="navigation", label="found", independent=True) for a in ("First", "Second")
]


def check():
    sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(plan).encode()))
    return flow(api)


r = check()
assert not r["verified"] and [x["verified"] for x in r["steps"]] == [False, True], r
plan[1]["target"] = "button"
assert check()["steps"][1]["verified"]
plan[1]["target"] = "unsupported"
refuses(check)
del plan[1]["target"]
plan[1]["independent"] = False
assert len(check()["steps"]) == 1
print("PASS independent partial recovery and dependent stop")

actions = runpy.run_path(str(Path(sys.argv[1]).with_name("actions.py")))
calls = []


def mock(op, *args):
    calls.append(op)
    if op == "ocr":
        return {"ref": "ref", "lines": [["Visible", 1, 2, 0.96]]}
    if op == "press":
        return {"changed": False}
    return {}


fake = dict(
    apps=lambda: {"Demo": "demo", "Calculator": "calc"},
    main=mock,
    norm=str.casefold,
    frame=lambda _: {"ref": "ref"},
    stable=lambda _: {"nodes": []},
)
batch = actions["batch"]
refuses(batch, fake, [{"open": "Demo"}, {"send": "hello"}])
assert not calls
plan = [{"open": "Demo"}, {"find": "Visible"}]
assert batch(fake, plan)["steps"][-1]["route"] == "ocr"
fake["stable"] = lambda _: {"nodes": [{"label": "Visible"}] * 2}
assert not batch(fake, plan)["verified"] and calls.count("ocr") == 1
fake["stable"] = lambda _: {"nodes": [{"label": "7", "role": "Button", "press": True}]}
fake["row"] = lambda *_: ["test"]
out = batch(fake, [{"open": "Calculator"}, {"press": "7"}, {"press": "7"}])
assert not out["verified"] and calls.count("press") == 1
refuses(actions["document"], fake, "Messages", "ref")
print("PASS fallback, ambiguity, no replay and editor isolation")
from dotpilot.visual import transition

view = dict(lines=[["New panel", 0, 0, 0.95]])
assert transition(False, view, "New panel") == "appeared"
assert transition(True, view, "New panel") == "already_visible"
assert transition(False, view, "Other") == "missing"
assert transition(False, dict(lines=view["lines"] * 2), "New panel") == "ambiguous"
assert transition(None, view, "New panel") == "unavailable"
print("PASS post-navigation evidence")

# Cross-tool learning using synthetic controls and OCR only.
import sqlite3, time, tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as scratch:
    home = Path(scratch)
    api["root"] = home
    base = home / "execution-memory"
    label = "FixtureOnly8392"
    visual = dict(
        image="unused", geometry_verified=True, window_id=1, lines=[[label, 10, 15, 0.96]]
    )
    nodes = []

    def mock_ui(op, app, *args):
        if op == "look":
            return dict(visual)
        if op == "list":
            return [["token", "Button", label, []] for _ in nodes]
        if op == "ocr":
            return dict(ref=app, lines=visual["lines"])
        raise AssertionError(op)

    api.update(main=mock_ui, stable=lambda app: dict(nodes=nodes))

    def assist(*args):
        sys.stdin = io.TextIOWrapper(io.BytesIO(label.encode()))
        return pilot["assist"](api, base, *args)

    plan = [dict(app="First", kind="navigation", label=label)]
    assert check()["steps"][0]["attempts"] == ["controls", "visual"]
    hit = assist("start", "First", "navigation")
    assert hit["steps"] == ["look", "ocr"] and hit["route_learned"]
    visual["lines"] = []
    nodes.append(dict(id=1, role="Button", label=label))
    assert check()["steps"][0]["attempts"] == ["visual", "controls"]
    assert assist("start", "First", "navigation")["steps"] == ["list", "list"]
    before = assist("stats", "First")
    nodes.append(dict(id=2, role="Button", label=label))
    assert not check()["verified"]
    assert not assist("start", "First", "navigation")["route_learned"]
    assert assist("stats", "First")["methods"] == before["methods"]
    assert before["sequences"][0]["successes"] == 2
    with sqlite3.connect(base / "steps.sqlite3") as db:
        assert label not in str(list(db.iterdump()))
        for route, seconds in [("controls", 0.2), ("visual", 0.04)] * 2:
            pilot["remember"](db, "Second", "search", route, True, time.monotonic() - seconds)
        assert pilot["ordered_routes"](db, "Second", "search")[0] == "visual"
        pilot["remember"](db, "Second", "search", "visual", False, time.monotonic())
        assert pilot["ordered_routes"](db, "Second", "search")[0] == "controls"
    assist("forget", "First")
    assert not any(assist("stats", "First").values())
    assert assist("stats", "Second")["methods"]
print(
    "PASS automatic learning, shared routes, fallback, latency, ambiguity, redaction and forget"
)


# No real applications or native controls in this test.
def test_background_batch():
    seen = []

    def simulate(api, app, labels):
        seen.append((app, list(labels)))
        return dict(
            verified=True,
            owner=7 if app == "Demo" else 9,
            checks=[dict(role="AXRadioButton", selected=i == 0, enabled=i == 1) for i in range(len(labels))],
        )

    pair = [{"background": ["Demo", key]} for key in ("First", "Second")]
    for bad in (
        {"open": "Demo"},
        {"send": "X"},
        {"background-tab": ["Clock", "Stopwatch"]},
        {"background": ["Terminal", "X"]},
        {"background": ["Demo", ""]},
        {"background": "abc"},
        pair[0],
    ):
        refuses(lambda: batch(fake, pair + [bad], inspect_group=simulate))
    assert not seen
    result = batch(fake, pair, inspect_group=simulate)
    assert seen == [("Demo", ["First", "Second"])]
    assert [r["enabled"] for r in result["steps"]] == [False, True]
    unknown = batch(fake, pair, inspect_group=lambda *_: dict(
        verified=True, owner=7, checks=[{"role": "AXButton"}, {"role": "AXButton", "enabled": None}]
    ))
    assert unknown["verified"] and all("enabled" not in s for s in unknown["steps"])
    assert result["verified"] and [r["selected"] for r in result["steps"]] == [True, False]
    result = batch(
        fake,
        pair + [{"background": ["Calculator", "7"]}, {"background": ["Demo", "Third"]}],
        inspect_group=simulate,
    )
    assert (
        result["stop"] and result["steps"][-1]["reason"] == "focus_changed" and len(seen) == 3
    )
    result = batch(fake, pair, inspect_group=lambda *_: dict(verified=True, owner=7, checks=[]))
    assert result["stop"] and len(result["steps"]) == 1 and not result["verified"]
    for error, reason in [
        ("Label not found", "label_not_found"),
        ("Ambiguous label", "ambiguous_label"),
        ("Target changed", "target_changed"),
        ("Stopped: focus or application changed", "focus_changed"),
        ("Inspection timed out", "inspection_timeout"),
        ("PrivateText", "background_unverified"),
    ]:

        def fail(*args, **kwargs):
            return subprocess.CompletedProcess([], 1, json.dumps(dict(error=error, index=1)))

        result = batch(dict(fake, driver="driver", run_helper=fail), pair)
        assert result["stop"] and result["steps"][0]["reason"] == reason
        assert result["steps"][0]["failed_step"] == 2 and "PrivateText" not in str(result)

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("helper", 9)

    for runner, reason in [
        (timeout, "inspection_timeout"),
        (lambda *a, **k: subprocess.CompletedProcess([], 1, b"bad"), "background_unverified"),
    ]:
        assert (
            batch(dict(fake, driver="driver", run_helper=runner), pair)["steps"][0]["reason"]
            == reason
        )


test_background_batch()

from dotpilot import desktop
from dotpilot.memory import lookup_kind, ordered_routes, prepare_learning, remember
import sqlite3

# Navigation should reach the native control. Submission is a separate command.
for app in ("WhatsApp", "Messages"):
    button = dict(id=1, role="Button", label="New Chat", press=True)
    state = dict(app=app, pid=42, nodes=[button])
    with patch.object(desktop, "stable", return_value=state), patch.object(
        desktop, "ax", return_value={"status": 0}
    ) as action:
        token = desktop.row(state, button)[0]
        result = pilot["main"]("press", app, token)
        assert result["performed"] == "press" and not result["verified"]
        action.assert_called_once()
        button["label"] = "Send"
        refuses(pilot["main"], "press", app, desktop.row(state, button)[0])
        action.assert_called_once()

other = dict(app="Demo", nodes=[dict(role="Window", label="Example"), field])
refuses(messaging.verify_target, other, "Example")
other["bundle_id"] = "local.demo.unsupported"
try:
    messaging.verify_target(other, "Example")
except ValueError as error:
    assert str(error) == "Unsupported messaging application"
else:
    raise AssertionError("Unsupported bundle accepted")
assert pilot["chat_failure"]("No unique active chat panel") == "panel_not_unique"
assert pilot["chat_failure"]("private name") == "unverified"
other["bundle_id"] = "com.apple.MobileSMS"
refuses(messaging.verify_target, other, "Example")
other["nodes"].append(dict(area, id=1))
assert messaging.verify_target(other, "Example") == field
refuses(messaging.bound, other, "Example", dict(field, parent=3))

with sqlite3.connect(":memory:") as history:
    prepare_learning(history)
    hint = lookup_kind("navigation", "text")
    remember(history, "Demo", hint, "visual", True, time.monotonic())
    assert ordered_routes(history, "Demo", hint)[0] == "visual"
    assert ordered_routes(history, "Demo", lookup_kind("navigation", "button"))[0] == "controls"
    assert lookup_kind("navigation") == "navigation"
    refuses(lookup_kind, "navigation", "private text")
print("PASS chat guards, recipient binding and separate lookup hints")
helper = Path(sys.argv[1]).with_name("background")
assert json.loads(subprocess.check_output([helper, "--self-test"]))["verified"]
print("PASS grouped checks, duplicate rejection, native failures, redaction and Swift fixtures")

# Exercise the four pre-click refusals without opening an application.
from dotpilot import navigation as nav
from subprocess import CompletedProcess
import json

for window, role, expected, code in [
    ("Other", "Button", "Example", "picker_unverified"),
    ("New Chat", "Group", "Example", "not_contact_button"),
    ("New Chat", "Button", "", "missing_name"),
    ("New Chat", "Button", "Other", "name_mismatch"),
]:
    view = dict(id=1, label=window, rect=[0, 0, 500, 500])
    inspection = CompletedProcess([], 0, stdout=json.dumps(view))
    with (
        patch.object(nav, "stable", return_value=dict(pid=1, nodes=[])),
        patch.object(nav, "widget", return_value=dict(role=role, label="Example")),
        patch.object(nav.subprocess, "run", return_value=inspection) as helper,
    ):
        try:
            nav.navigation("chatrow", "WhatsApp", "token", expected)
        except ValueError as error:
            assert pilot["chat_failure"](str(error)) == code
        else:
            raise AssertionError("Unexpected contact action")
        helper.assert_called_once()
        assert helper.call_args.args[0][2] == "inspect"
assert pilot["chat_failure"](
    "Click performed, navigation unverified: New chat still visible"
) == "after_click_picker_still_visible"
print("PASS contact selection diagnostics and redaction")

from dotpilot import controls, memory
from tempfile import TemporaryDirectory

def check_learned_tab():
    calls = []
    node = dict(role="RadioButton", label="Timer", selected=True, press=True)
    start = dict(role="Button", label="Start", press=True, enabled=False)
    api = dict(
        apps=lambda: {"Demo": "/demo"}, main=lambda *a: calls.append(a),
        front=lambda: "/demo", same=lambda a, b: a == b,
        frame=lambda app: {"ref": "stable"}, norm=desktop.norm,
        stable=lambda app: {"nodes": [node, start]},
        familiar_tab=memory.familiar_tab, observed_lookup=memory.observed_lookup,
    )
    plan = [{"open": "Demo"}, {"tab": "Timer"}, {"find": "Start"}]
    with TemporaryDirectory() as tmp, patch.object(memory, "root", Path(tmp)):
        first = batch(api, plan)
        assert first["verified"] and first["steps"][1]["learned"]
        assert first["steps"][2]["enabled"] is False
        second = batch(api, plan)
        assert second["verified"] and second["steps"][0]["memory_used"]
        assert calls == [("open", "Demo")]
        api["front"] = lambda: "/different"
        assert batch(api, plan)["verified"] and len(calls) == 2
        api["front"] = lambda: "/demo"
        api["stable"] = lambda app: {"nodes": [node, start, start]}
        assert batch(api, plan)["steps"][-1]["reason"] == "ambiguous"
        with sqlite3.connect(Path(tmp) / "execution-memory/steps.sqlite3") as db:
            assert not any("Start" in line or "Timer" in line for line in db.iterdump())
            assert db.execute("select count(*) from trials where kind='navigation:button'").fetchone()[0] == 3
    print("PASS automatic lookup memory, foreground shortcut, live ambiguity and redaction")


def check_self_selection():
    name = "Example (You)"
    panel = dict(area, label="Messages in chat with \u200eYou")
    header = dict(title, label=name)
    selected = dict(role="StaticText", label=name + " Double tap", selected=True)
    base = dict(pid=5, bundle_id="net.whatsapp.WhatsApp", nodes=[panel, header, dict(field, id=8)])
    good = dict(base, nodes=base["nodes"] + [selected])
    verify = lambda: controls.foreground("target", ["WhatsApp", name])
    with patch.object(controls, "frame", return_value={"ref": "one"}), patch.object(
        controls, "stable", side_effect=[base, good]
    ), patch.object(controls.time, "sleep"):
        assert verify()["verified"]
    with patch.object(controls, "frame", side_effect=[{"ref":"one"}, {"ref":"two"}]), patch.object(
        controls, "stable", side_effect=[base, good]
    ), patch.object(controls.time, "sleep"):
        refuses(verify)
    for bad in [dict(base, nodes=good["nodes"] + [selected]),
                dict(base, nodes=[dict(panel, label="Messages in chat with Other"), header, field, selected])]:
        with patch.object(controls, "frame", return_value={"ref":"one"}), patch.object(
            controls, "stable", return_value=bad
        ) as read:
            refuses(verify)
            read.assert_called_once()
    refuses(messaging.verify_target, base, name)
    print("PASS delayed self selection, changed focus, duplicate selection and mismatched panel")


check_learned_tab()
check_self_selection()

from dotpilot.memory import record_search_focus, search_focus_hint

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    assert not search_focus_hint(base)
    sample = dict(app_version="26.46.72", focus_route="app", input_verified=True,
                  query="DO_NOT_PERSIST", verified=False)
    for patch in (dict(reused=True), dict(input_verified=False), dict(app_version="invalid"),
                  dict(focus_route="unknown")):
        assert not record_search_focus(base, {**sample, **patch}, time.monotonic())
    assert not search_focus_hint(base)
    assert record_search_focus(base, sample, time.monotonic() - 0.1)
    hint = search_focus_hint(base)
    assert hint["DP_SEARCH_VERSION"] == "26.46.72" and hint["DP_SEARCH_ROUTE"] == "app"
    assert int(hint["DP_SEARCH_MS"]) >= 99
    with sqlite3.connect(base / "steps.sqlite3") as db:
        assert "DO_NOT_PERSIST" not in "".join(db.iterdump())
        assert db.execute("select ms from trials").fetchone()[0] >= 99
        db.execute("update trials set updated=0")
    assert not search_focus_hint(base)
print("PASS versioned WhatsApp focus history, expiry and redaction")


def check_owned_recovery():
    from unittest.mock import patch
    name = "Example (You)"
    selected = dict(role="StaticText", label=name, selected=True)
    nodes = [dict(area, label="Messages in chat with You"), dict(title, label=name),
             dict(field, id=8), selected]
    clean = dict(pid=5, bundle_id="net.whatsapp.WhatsApp", nodes=nodes)
    duplicate = dict(clean, nodes=nodes + [dict(selected, role="GenericElement")])
    with tempfile.TemporaryDirectory() as folder, patch.object(controls, "root", Path(folder)):
        def issue():
            state = dict(menu=True, input_verified=True, _stamp="x" * 44)
            controls.remember_search(state, "one")
            assert "_stamp" not in state

        for extra in [dict(menu=False), dict(reused=True), dict(input_verified=False)]:
            controls.remember_search(dict(dict(menu=True, input_verified=True, _stamp="x"*44),
                                          **extra), "one")
            assert not controls.search_ticket().exists()
        with patch.object(controls.subprocess, "run") as run:
            issue()
            assert not controls.close_owned_search("two", True)
            issue()
            with patch.object(controls.time, "time", return_value=time.time()+100):
                assert not controls.close_owned_search("one", True)
            run.assert_not_called()
        mirror = dict(selected, parent=1, rect=[3, 5, 50, 12])
        pair = dict(clean, nodes=nodes[:-1]+[mirror, dict(mirror, role="GenericElement")])
        assert controls.mirrored_selection(pair, name)
        assert not controls.mirrored_selection(duplicate, name)
        with patch.object(controls, "frame", return_value=dict(ref="one")), patch.object(
            controls, "stable", side_effect=[pair, clean]
        ), patch.object(controls.subprocess, "run", return_value=CompletedProcess(
            [], 0, stdout=b'{"closed":true}')) as helper:
            assert controls.foreground("target", ["WhatsApp", name])["search_closed"]
            assert helper.call_args.args[0][-1] == "--refresh-empty"
        for fresh, ok in [(clean, True), (duplicate, False), (dict(clean, pid=6), False),
                          (dict(clean, nodes=nodes[:-1]), False),
                          (dict(clean, nodes=[nodes[0], dict(title, label="Other"), *nodes[2:]]), False)]:
            issue()
            with patch.object(controls, "frame", return_value=dict(ref="one")), patch.object(
                controls, "stable", side_effect=[duplicate, fresh]
            ), patch.object(controls.subprocess, "run", return_value=CompletedProcess(
                [], 0, stdout=b'{"closed":true}')) as helper:
                if ok:
                    assert controls.foreground("target", ["WhatsApp", name])["search_closed"]
                else:
                    refuses(controls.foreground, "target", ["WhatsApp", name])
                helper.assert_called_once()
                assert not controls.search_ticket().exists()
    print("PASS one-shot sidebar recovery, stale tickets and recipient revalidation")


check_owned_recovery()


def check_composer_focus(panel, heading):
    area = dict(panel, id=1)
    title = dict(heading, id=2)
    from unittest.mock import patch
    m = messaging
    window = dict(pid=7, id=3, ref="same", focus="AXGroup")
    editor = dict(field, id=4, content="", focused=False)
    state = dict(pid=7, bundle_id="net.whatsapp.WhatsApp", nodes=[area, title, editor])
    focused = dict(editor, focused=True)
    good = dict(state, nodes=[area, title, focused])
    other = dict(state, nodes=[area, dict(title, label="Other"), editor])
    occupied = dict(state, nodes=[area, title, dict(editor, content="prior")])
    changed = dict(state, nodes=[area, title, dict(editor, id=5)])
    args = ["WhatsApp", "token", "Example"]
    for before, after, win, calls in [
        (other, good, window, 0), (occupied, good, window, 0), (changed, good, window, 0),
        (state, good, dict(window, focus="AXTextField"), 0),
        (state, good, dict(window, ref="other"), 0), (state, other, window, 1),
        (state, occupied, window, 1), (state, state, window, 1),
    ]:
        with patch.object(m, "frame", return_value=win), patch.object(
            m, "invoke", return_value=dict(clicked=True)
        ) as click, patch.object(m, "stable", return_value=after), patch.object(m.time, "sleep"):
            refuses(m.recover_composer, "WhatsApp", window, editor, before, "Example")
            assert click.call_count == calls

    for already in (False, True):
        reads = [state] + ([] if already else [state]) + [good, good,
                 dict(good, nodes=[area, title, dict(focused, content="test")])]
        with patch.object(m, "frame", return_value=window), patch.object(
            m, "stable", side_effect=reads
        ), patch.object(m, "ax", return_value=dict(status=0)), patch.object(
            m, "widget", side_effect=[editor, focused]
        ), patch.object(m, "invoke", return_value=dict(clicked=True)) as click, patch.object(
            m, "native", return_value={}
        ) as write, patch.object(m, "editable", return_value="test"), patch.object(m.time, "sleep"):
            result = m.edit_control("draft", "WhatsApp", window, args)
            assert result["verified"] and not result["submitted"]
            assert click.call_count == int(not already)
            write.assert_called_once_with("WhatsApp", window, "type", data=b"test")
    print("PASS draft focus fallback, recipient and window changes, occupied editor, no replay")


check_composer_focus(area, title)


def check_prepare():
    from unittest.mock import patch
    from dotpilot import controls as c, messaging as m

    window = dict(ref="original")
    editor = dict(field, id=4, content="", focused=True)
    panel, header = dict(area, id=1), dict(title, id=2)
    empty = dict(pid=7, bundle_id="net.whatsapp.WhatsApp", nodes=[panel, header, editor])
    body = "Hello\n\nتوقيع"
    filled = dict(empty, nodes=[panel, header, dict(editor, content=body)])
    wrong = dict(empty, nodes=[panel, dict(header, label="Other"), editor])
    changed = dict(empty, nodes=[panel, header, dict(editor, content="changed")])
    for start, current, last, ref, writes, success in [
        (empty, empty, filled, "original", 1, True),
        (filled, empty, filled, "original", 0, False),
        (empty, wrong, filled, "original", 0, False),
        (empty, empty, filled, "other", 0, False),
        (empty, empty, changed, "original", 1, False),
    ]:
        with patch.object(c, "frame", side_effect=[window, window, dict(ref=ref), window]), \
             patch.object(c, "stable", return_value=start), patch.object(m, "frame", return_value=window), \
             patch.object(m, "stable", side_effect=[empty, empty, current, filled, filled, last]), \
             patch.object(m, "ax", return_value=dict(status=0)), patch.object(m.time, "sleep"), \
             patch.object(m, "native", return_value={}) as write, \
             patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(body.encode()))):
            args = ("prepare", "WhatsApp", "Example")
            if success:
                result = pilot["main"](*args)
                assert result["verified"] and result["token"] and not result["submitted"]
            else:
                refuses(pilot["main"], *args)
            assert write.call_count == writes
            if writes:
                write.assert_called_once_with("WhatsApp", window, "type", data=body.encode())
    print("PASS prepare exact text, occupied draft, changed recipient, window and final text")


def check_paths():
    import sqlite3
    from dotpilot.routing import route, HISTORY
    from dotpilot.memory import assist

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        args = (base, "WhatsApp", "send", "native", "web")
        assert route(*args)["why"] == "insufficient_time"
        assert route(*args, "--busy")["use"] is None
        assert route(*args, "--last", "native", "verified", 1200, 3)["use"] is None
        assert route(*args, "--last", "web", "verified", 1200, 2)["why"] == "tie"
        assert route(base, "Mail", "read", "web", "--last", "web", "verified", "-", 3) == dict(use="web", wins=1, n=1, calls=3)
        assert route(*args[:4])["use"] == "native"
        assert route(*args, "--last", "web", "failed", 100, 1)["use"] == "native"
        assert route(*args, "--last", "native", "failed", 10, 1)["use"] is None
        assert route(*args, "background", "--busy")["use"] == "background"
        assert route(base, "WhatsApp", "read", "web")["n"] == 0
        refuses(route, *args, "--last", "unknown", "verified", 1, 2)
        for _ in range(9):
            result = route(*args, "--last", "native", "verified", 10, 1)
        assert result["paths"]["native"]["wins"] == result["paths"]["native"]["n"] == 8
        with sqlite3.connect(base / "steps.sqlite3") as db:
            plan = db.execute("EXPLAIN QUERY PLAN " + HISTORY, ("WhatsApp", "send", "web", 0))
            assert "path_lookup" in str(plan.fetchall())
            assert db.execute("select count(*) from path_samples where route='native'").fetchone()[0] == 8
            db.execute("update path_samples set updated=0")
        assert route(*args)["why"] == "insufficient_time"
        route(*args, "--last", "web", "verified", 10, 1)
        assist({}, base, "forget", "WhatsApp")
        assert route(*args)["why"] == "insufficient_time"
    print("PASS indexed routes, scope, ties, busy, failures, retention, expiry and forget")


check_prepare()
check_paths()


def check_pending_learning():
    import sqlite3
    import time
    from unittest.mock import patch
    from dotpilot import memory
    from dotpilot.routing import learn, route

    with tempfile.TemporaryDirectory() as tmp, patch.object(memory, "root", Path(tmp)):
        base = Path(tmp) / "execution-memory"
        event = "123abc123abc:WhatsApp:send:web:verified:-:3"
        assert learn(base, event) and learn(base, event)
        assert route(base, "WhatsApp", "send", "web")["n"] == 1
        assert not learn(base, "not an event")
        assert not learn(base, event.replace("verified", "uncertain"))
        assert not learn(base, event.replace("web", "private label"))
        assert not learn(base, event.replace(":-:3", ":0:-1"))
        with sqlite3.connect(base / "steps.sqlite3") as db:
            db.execute("begin immediate")
            assert not learn(base, event.replace("123abc", "456abc"))
            db.rollback()
        memory.assist({}, base, "forget", "WhatsApp")
        assert learn(base, event)
        assert route(base, "WhatsApp", "send", "web")["n"] == 1

        def observe(steps, ok):
            assert memory.record_batch("Clock", steps, ok, time.monotonic())
            return route(base, "Clock", "navigate", "native")

        steps = ["batch/open", "batch/tab", "batch/find", "batch/read"]
        assert "steps" not in observe(steps, True)
        assert observe(steps, True)["steps"] == "open+tab+find+read"
        assert "steps" not in observe(steps, False)
        assert "steps" not in observe(steps, True)
        assert observe(steps, True)["n"] == 0
        assert "steps" not in route(base, "Clock", "read", "native")
        for _ in range(2):
            memory.record_batch("Messages", ["prepare"], True, time.monotonic())
        assert route(base, "Messages", "draft", "native")["steps"] == "prepare"
        assert "steps" not in route(base, "Messages", "send", "native")
    print("PASS pending feedback, deduplication, busy DB, forget, recipe promotion and reset")


check_pending_learning()


def check_alternative():
    import sqlite3
    from dotpilot.routing import route, learn
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        args = (base, "Demo", "schedule", "connector", "native")
        sample = "ab0123456789:Demo:schedule:connector>native:verified:-:-"
        assert route(*args)["use"] is None
        assert learn(base, sample) and learn(base, sample)
        assert route(*args)["use"] == "native"
        assert route(*args, "--busy")["use"] is None
        assert route(base, "Demo", "read", "connector")["n"] == 0
        for bad in ("connector>connector", "connector>unknown", "web>native>local"):
            assert not learn(base, sample.replace("connector>native", bad))
        assert not learn(base, sample.replace("verified", "failed"))
        with sqlite3.connect(base / "steps.sqlite3") as db:
            assert db.execute("select route,ok,ms,calls from path_samples order by route").fetchall() == [
                ("connector", 0, None, None), ("native", 1, None, None)]
        assert learn(base, "ab0123456790:Demo:schedule:connector:verified:200:1")
        assert route(*args)["use"] is None
    print("PASS paired fallback, isolation, dedup, missing metrics, busy and recovery")


check_alternative()

def check_measured_speed():
    from dotpilot.routing import route
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for task, fast, slow in (("read", "computer", "connector"),
                                 ("search", "connector", "computer"),
                                 ("send", "native", "web"), ("draft", "web", "native")):
            def observe(path, ms, calls):
                return route(base, "Demo", task, fast, slow, "--last",
                             path, "verified", ms, calls)
            for _ in range(5):
                observe(slow, 900, 1)
            assert observe(fast, "-", 2)["use"] is None
            for ms in (100, 5000, 120):
                hint = observe(fast, ms, 4)
            assert hint["use"] == fast and hint["paths"][fast]["ms"] == 120
            assert hint["paths"][fast]["timed"] == 3
            assert route(base, "Demo", task, slow, fast) == hint
            assert route(base, "Demo", task, fast, slow, "local")["use"] == fast
        assert route(base, "Demo", "read", "connector", "computer", "--busy")["use"] == "connector"
    print("PASS measured speed in both directions, unknowns, outliers, scope and order")


check_measured_speed()
