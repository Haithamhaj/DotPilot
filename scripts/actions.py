"""Local, bounded operations. No arbitrary commands in a batch."""
import json
import plistlib
import time
import re
import sys
from pathlib import Path


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def info(api, name):
    apps = api["apps"]()
    matches = [k for k in apps if api["norm"](k) == api["norm"](name)]
    check(len(matches) == 1, "Unknown, ambiguous or excluded application")
    key = matches[0]
    with (Path(apps[key]) / "Contents/Info.plist").open("rb") as f:
        data = plistlib.load(f)
    return dict(name=key, bundle=data.get("CFBundleIdentifier"),
                version=data.get("CFBundleShortVersionString"), build=data.get("CFBundleVersion"))


def document(api, app, ref):
    check(app == "TextEdit", "Unsupported document editor")
    value = api["editable"](True)
    w = api["frame"](app)
    check(ref == w["ref"] and w.get("focus") == "AXTextArea", "Window or field changed")
    result = api["native"](app, w, "document", data=value.encode())
    check(result.get("verified") and api["frame"](app)["ref"] == ref, "Inspect document before retry")
    return dict(verified=True, lines=value.count("\n")+1, saved=False)


def validate(plan, apps):
    check(isinstance(plan,list) and 1 <= len(plan) <= 16, "Expected 1-16 steps")
    for step in plan:
        check(isinstance(step,dict) and len(step)==1,"One action per step")
        op,arg = next(iter(step.items()))
        check(op in ("open","info","find","press","tab","read"),"Unsupported step")
        check(isinstance(arg,str) and arg.strip() and arg.isprintable() and len(arg)<=95,"Invalid label")
        if op in ("open","info"):
            check(arg in apps,"Unknown or excluded application")
    check("open" in plan[0] or "info" in plan[0],"Start with open or info")


def match(api, state, label):
    norm=api["norm"]
    nodes=[n for n in state["nodes"] if norm(n["label"])==norm(label)]
    check(len(nodes)<=1,"ambiguous")
    return nodes[0] if nodes else None


def batch(api, plan):
    validate(plan,api["apps"]())
    main=api["main"]
    steps=[]
    app=window=None
    snapshot=None
    for idx,instruction in enumerate(plan):
        op,arg=next(iter(instruction.items()))
        step=dict(op=op,verified=False)
        steps.append(step)
        try:
            if op not in ("find","read"):snapshot=None
            if window and op in ("open","info"):
                check(api["frame"](app)["ref"]==window,"focus_changed")
            if op=="info":
                step.update(result=info(api,arg),route="bundle")
            elif op=="open":
                main("open",arg)
                app=arg
                first=api["frame"](app)
                if "id" in first and "pid" in first:
                    settled=api["frame"](app)
                    check((first["id"],first["pid"])==(settled["id"],settled["pid"]),"focus_changed")
                    if first["ref"]!=settled["ref"]:
                        time.sleep(.15)
                        check(api["frame"](app)["ref"]==settled["ref"],"focus_changed")
                    first=settled
                window=first["ref"]
                step.update(route="workspace")
            else:
                check(window is not None,"missing_open")
                if snapshot is None:snapshot=api["stable"](app)
                state=snapshot
                if op not in ("find","read"):snapshot=None
                target=match(api,state,arg) if op!="read" else None
                if op=="find" and target is None:
                    snapshot=None
                    pic=main("ocr",app)
                    check(pic.get("ref")==window,"focus_changed")
                    hits=[line for line in pic["lines"] if api["norm"](line[0])==api["norm"](arg)]
                    check(len(hits)==1 and hits[0][3]>=.85,"no_unique_visual_match")
                    step.update(route="ocr",label=arg)
                elif op=="read":
                    matches=[n for n in state["nodes"] if n["role"]==arg and n["label"].strip()]
                    check(len(matches)==1 and arg in ("Heading","StaticText","RadioButton","Slider"),"ambiguous_read")
                    step.update(route="controls",label=api["short"](matches[0]))
                else:
                    check(target is not None,"missing_label")
                    step.update(route="controls",label=arg)
                    if op=="press":
                        check(app=="Calculator" and (re.fullmatch(r'[0-9+\-−×÷=.%*/]',arg)
                              or arg in ('Add','Subtract','Multiply','Divide','Equals','Point','Percent','All Clear','Open Parenthesis','Close Parenthesis'))
                              and target["role"]=="Button" and target.get("press"),"unsupported_press")
                    if op=="tab":
                        check(target["role"]=="Tab" or (target["role"]=="RadioButton" and target.get("press")),"unsupported_tab")
                    if op in ("press","tab"):
                        if op=="tab" and target.get("selected"):
                            step["route"]="already_selected"
                        else:
                            check(api["frame"](app)["ref"]==window,"focus_changed")
                            route="press" if target.get("press") else "select"
                            step["route"]=route
                            token=api["row"](state,target)[0]
                            if op=="tab" and route=="press" and "basic" in api:
                                snapshot=api["basic"]("press",app,token,return_state=True)
                            else:
                                outcome=main(route,app,token)
                            if op=="tab":
                                if snapshot is None:snapshot=api["stable"](app)
                                current=match(api,snapshot,arg)
                                if not (current and current.get("selected")):
                                    time.sleep(.28)
                                    check(api["frame"](app)["ref"]==window,"focus_changed")
                                    snapshot=api["stable"](app)
                                    current=match(api,snapshot,arg)
                                check(current and current["role"]==target["role"] and current.get("selected"),"selection_unconfirmed")
                                step["evidence"]="selected_control"
                            else:
                                check(outcome.get("changed"),"change_unconfirmed")
                                step["evidence"]="interface_changed"
                    if op=="find":
                        step["selected"]=bool(target.get("selected"))
                if snapshot is None or idx+1==len(plan) or not set(plan[idx+1]).intersection(("find","read")):
                    check(api["frame"](app)["ref"]==window,"focus_changed")
            step["verified"]=True
        except Exception as e:
            msg=str(e)
            step["reason"]=msg if msg in ("ambiguous","focus_changed","missing_open","no_unique_visual_match",
                "ambiguous_read","missing_label","unsupported_press","unsupported_tab","selection_unconfirmed",
                "change_unconfirmed") else "inspection_or_action_failed"
            return dict(verified=False,steps=steps,stop=True)
    return dict(verified=True,steps=steps)


def dispatch(api, op, *args):
    if op=="info":return info(api,*args)
    if op=="document":return document(api,*args)
    check(not args,"Pass the plan as JSON on stdin")
    plan=json.loads(sys.stdin.buffer.read(8193).decode())
    started=time.monotonic()
    result=batch(api,plan)
    if 'record_batch' in api:
        app=next(iter(plan[0].values()))
        result['metrics_saved']=api['record_batch'](app,['batch/'+step['op'] for step in result['steps']],result['verified'],started)
    return result
