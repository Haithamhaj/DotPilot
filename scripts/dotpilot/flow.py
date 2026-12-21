"""Verify consecutive observations and record lookup outcomes."""

import sys
import json
import time
import sqlite3
from pathlib import Path
from dotpilot.desktop import norm, require
from dotpilot.memory import lookup_kind, ordered_routes, pattern, prepare_learning, remember


def flow(api):
    apps, frame, stable = api["apps"], api["frame"], api["stable"]
    main, front, same = api["main"], api["front"], api["same"]
    root = api["root"]
    # Only the planner supplies expected UI labels. No instructions or replay from screen text.
    plan = json.loads(sys.stdin.buffer.read(16385).decode("utf8"))
    require(isinstance(plan, list) and 1 <= len(plan) <= 6, "Expected 1-6 scoped observations")
    paths = apps()
    for s in plan:
        require(
            isinstance(s, dict)
            and {"app", "kind", "label"} <= set(s) <= {"app", "kind", "label", "independent", "target"}
            and type(s.get("independent", False)) is bool
            and all(isinstance(s[k], str) for k in ("app", "kind", "label")),
            "Invalid observation",
        )
        lookup_kind(s["kind"], s.get("target"))
        require(
            s["app"] in paths
            and s["kind"] in ("navigation", "search", "files", "chat", "mail", "web"),
            "Unknown application or kind",
        )
        require(
            0 < len(s["label"]) <= 95 and s["label"].isprintable() and norm(s["label"]),
            "Expected short UI label",
        )
    base = root / "execution-memory"
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(base / "steps.sqlite3", timeout=4)
    details = []
    completed = False
    last = None

    def guard():
        if last:
            require(frame(last[0])["ref"] == last[1], "Focus or window changed")

    def observe(route):
        guard()
        if route == "controls":
            d = stable(app)
            hits = [
                (n["id"], n["role"], n.get("rect")) for n in d["nodes"] if norm(n["label"]) == q
            ]
        else:
            pic = main("look", app)
            try:
                require(
                    pic.get("geometry_verified")
                    and pic.get("window_id") == w["id"]
                    and not pic.get("ocr_unavailable"),
                    "Unverified view",
                )
                matches = [l for l in pic.get("lines", []) if norm(l[0]) == q]
                require(all(l[3] >= 0.85 for l in matches), "Uncertain visual match")
                hits = [(l[1], l[2]) for l in matches]
            finally:
                path = Path(pic["image"])
                if path.parent == root / "dotpilot-views" and path.name.startswith("visual-"):
                    path.unlink(missing_ok=True)
        guard()
        require(len(hits) <= 1, "Ambiguous label")
        return hits

    try:
        db.execute(
            "create table if not exists routes(app text,kind text,route text,updated integer,primary key(app,kind))"
        )
        db.execute("delete from routes where updated<?", (int(time.time()) - 30 * 86400,))
        db.commit()
        prepare_learning(db)
        started = time.monotonic()
        for i, s in enumerate(plan):
            app, kind, q = s["app"], lookup_kind(s["kind"], s.get("target")), norm(s["label"])
            rec = dict(step=i + 1, app=app, verified=False, attempts=[])
            details.append(rec)
            guard()
            if not same(front(), paths[app]):
                guard()
                main("open", app)
            w = frame(app)
            if last and last[0] == app:
                guard()
            last = (app, w["ref"])
            for route in ordered_routes(db, app, kind):
                attempt = time.monotonic()
                rec["attempts"].append(route)
                hits = observe(route)
                if not hits:
                    remember(db, app, kind, route, False, attempt)
                    continue
                time.sleep(0.12)
                require(observe(route) == hits, "Target changed")
                rec.update(verified=True, route=route)
                remember(db, app, kind, route, True, attempt)
                break
            if not rec["verified"]:
                rec["reason"] = "No exact match"
                if not all(x.get("independent") for x in plan):
                    raise ValueError("No exact match")
        guard()
        if not all(step["verified"] for step in details):
            return dict(
                verified=False,
                scope="observations_only",
                steps=details,
                reason="Partial observations",
                stop=True,
            )
        completed = True
        return dict(verified=True, scope="observations_only", steps=details)
    except Exception as ex:
        known = (
            "Ambiguous label",
            "No exact match",
            "Target changed",
            "Unverified view",
            "Uncertain visual match",
            "Focus or window changed",
        )
        reason = str(ex) if str(ex) in known else "Focus, window or inspection unavailable"
        return dict(
            verified=False, scope="observations_only", steps=details, reason=reason, stop=True
        )
    finally:
        try:
            if details:
                pattern(
                    db,
                    plan[0]["app"],
                    ["flow/" + s["kind"] for s in plan[: len(details)]],
                    completed,
                    started,
                )
        except sqlite3.Error:
            pass
        finally:
            db.close()
