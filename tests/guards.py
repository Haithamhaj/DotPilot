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

area = dict(role="Group", label="Messages in chat with Example", parent=1, rect=[0,0,600,600])
title = dict(role="Button", label="Example", parent=1, rect=[10,10,100,30])
field = dict(role="TextArea", label="", parent=1, rect=[10,500,500,70])
tree = dict(app="WhatsApp", nodes=[area,title,field])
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
print("PASS fixture recipient, composer, ambiguity and multiline checks")

import datetime, json, subprocess
from pathlib import Path
sidebar = Path(sys.argv[1]).with_name("sidebar33")
assert json.loads(subprocess.check_output([sidebar, "--self-test"]))["passed"]
hint=pilot["date_hint"]
now=datetime.datetime.fromisoformat("2026-12-21T01:30:00+03:00")
assert hint({"dateLabel":"Today at 11:35 AM"},now)["reason"]=="future_or_stale_label"
assert hint({"dateLabel":"Yesterday, 11:35 AM"},now)["date"]=="2026-12-20"
assert hint({"dateLabel":"أمس، ١١:٣٥ ص"},now)["time"]=="11:35:00"
assert not hint({"dateLabel":"Today"},now)["verified"]
assert hint({"dateEpoch":now.timestamp()-3600},now)["verified"]
assert hint({},now)["reason"]=="no_attached_date"
assert pilot["search_reason"]("different existing query")=="occupied"
assert pilot["search_reason"]("secret input")=="unclassified"
print("PASS sidebar reuse, refusal, redaction and relative dates")

# Offline flow with two synthetic applications. The first lacks the requested label.
flow=pilot["flow"]
api=flow.__globals__
api.update(apps=lambda:{"First":"First","Second":"Second"},frame=lambda app:{"id":1,"ref":app},
    front=lambda: {},same=lambda *a:True,stable=lambda app:{"nodes":[] if app=="First" else [{"label":"found","id":1,"role":"Button"}]},
    main=lambda *a:{"geometry_verified":True,"window_id":1,"image":"unused","lines":[]})
plan=[dict(app=a,kind="navigation",label="found",independent=True) for a in ("First","Second")]
def check():
    sys.stdin=io.TextIOWrapper(io.BytesIO(json.dumps(plan).encode()))
    return flow()
r=check()
assert not r["verified"] and [x["verified"] for x in r["steps"]]==[False,True],r
plan[1]["independent"]=False
assert len(check()["steps"])==1
print("PASS independent partial recovery and dependent stop")

actions=runpy.run_path(str(Path(sys.argv[1]).with_name("actions.py")))
calls=[]
def mock(op,*args):
    calls.append(op)
    if op=="ocr":return {"ref":"ref","lines":[["Visible",1,2,.96]]}
    if op=="press":return {"changed":False}
    return {}
fake=dict(apps=lambda:{"Demo":"demo","Calculator":"calc"},main=mock,norm=str.casefold,
          frame=lambda _:{"ref":"ref"},stable=lambda _:{"nodes":[]})
batch=actions["batch"]
refuses(batch,fake,[{"open":"Demo"},{"send":"hello"}])
assert not calls
plan=[{"open":"Demo"},{"find":"Visible"}]
assert batch(fake,plan)["steps"][-1]["route"]=="ocr"
fake["stable"]=lambda _:{"nodes":[{"label":"Visible"}]*2}
assert not batch(fake,plan)["verified"] and calls.count("ocr")==1
fake["stable"]=lambda _:{"nodes":[{"label":"7","role":"Button","press":True}]}
fake["row"]=lambda *_:["test"]
out=batch(fake,[{"open":"Calculator"},{"press":"7"},{"press":"7"}])
assert not out["verified"] and calls.count("press")==1
refuses(actions["document"],fake,"Messages","ref")
print("PASS fallback, ambiguity, no replay and editor isolation")
transition=pilot["transition"]
view=dict(lines=[["New panel",0,0,.95]])
assert transition(False,view,"New panel")=="appeared"
assert transition(True,view,"New panel")=="already_visible"
assert transition(False,view,"Other")=="missing"
assert transition(False,dict(lines=view["lines"]*2),"New panel")=="ambiguous"
assert transition(None,view,"New panel")=="unavailable"
print("PASS post-navigation evidence")
