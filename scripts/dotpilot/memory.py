"""SQLite lookup history, route selection and resumable task metadata."""

import sys
import time
import uuid
import sqlite3
from dotpilot.runtime import root


def prepare_patterns(db):
    db.executescript("""
    create table if not exists patterns(app text,steps text,ok integer,ms integer,updated integer);
    create index if not exists pattern_recent on patterns(app,updated);
    create index if not exists pattern_age on patterns(updated);
    """)


def prepare_learning(db):
    prepare_patterns(db)
    db.executescript(
        """
    create table if not exists routes(app text,kind text,route text,updated integer,primary key(app,kind));
    create table if not exists trials(app text,kind text,route text,hit integer,ms integer,updated integer);
    create index if not exists trials_by_app on trials(app,kind,route);
    create index if not exists focus_recent on trials(app,updated)
        where hit=1 and kind glob 'focus/*';
    """
    )
    cutoff = int(time.time()) - 30 * 86400
    for table in ("routes", "trials", "patterns"):
        db.execute("delete from " + table + " where updated<?", (cutoff,))
    for app, kind, route, stamp in db.execute(
        "select * from routes where kind like 'flow/%'"
    ).fetchall():
        db.execute(
            (
                "insert into routes values(?,?,?,?) on conflict(app,kind) do update set "
                "route=excluded.route,updated=excluded.updated where "
                "excluded.updated>routes.updated"
            ),
            (app, kind[5:], route, stamp),
        )
    db.execute("delete from routes where kind like 'flow/%'")
    db.commit()


def remember(db, app, kind, route, hit, started):
    now = int(time.time())
    key = (app, kind, route)
    ms = max(1, round((time.monotonic() - started) * 1000))
    with db:
        db.execute("insert into trials values(?,?,?,?,?,?)", (*key, int(hit), ms, now))
        db.execute(
            (
                "delete from trials where app=? and kind=? and route=? and rowid not in "
                "(select rowid from trials where app=? and kind=? and route=? order by "
                "rowid desc limit 12)"
            ),
            key + key,
        )
        if not hit:
            db.execute("delete from routes where app=? and kind=? and route=?", key)
            return
        # Use measured latency only when both methods have repeated evidence.
        rows = db.execute(
            """select route,count(*),avg(hit),avg(case when hit=1 then ms end)
            from trials where app=? and kind=? group by route""",
            (app, kind),
        ).fetchall()
        if len(rows) == 2 and all(r[1] >= 2 and r[3] is not None for r in rows):
            best = max(rows, key=lambda r: (r[2], -r[3]))
            last = db.execute(
                "select hit from trials where app=? and kind=? and route=? order by rowid desc limit 1",
                (app, kind, best[0]),
            ).fetchone()
            if last[0]:
                route = best[0]
        db.execute("insert or replace into routes values(?,?,?,?)", (app, kind, route, now))


def lookup_kind(kind, target=None):
    if kind not in ("chat", "mail", "search", "web", "navigation", "files"):
        raise ValueError("Unknown task type")
    if target is None:
        return kind
    if target not in ("button", "text", "field", "tab"):
        raise ValueError("Unknown target hint")
    return f"{kind}:{target}"


def ordered_routes(db, app, kind):
    pref = db.execute("select route from routes where app=? and kind=?", (app, kind)).fetchone()
    if pref:
        return ["visual", "controls"] if pref[0] == "visual" else ["controls", "visual"]
    last = db.execute(
        "select route,hit from trials where app=? and kind=? order by rowid desc limit 1",
        (app, kind),
    ).fetchone()
    return (
        ["visual", "controls"]
        if last and last[0] == "controls" and not last[1]
        else ["controls", "visual"]
    )


def pattern(db, app, steps, ok, started):
    # Only validated operation names, never arguments, labels, targets or text.
    with db:
        db.execute(
            "insert into patterns values(?,?,?,?,?)",
            (
                app,
                " > ".join(steps),
                int(ok),
                round((time.monotonic() - started) * 1000),
                int(time.time()),
            ),
        )
        db.execute(
            "delete from patterns where app=? and rowid not in (select rowid from patterns where app=? order by rowid desc limit 40)",
            (app, app),
        )


def record_batch(app, steps, ok, started):
    # Never let a telemetry failure turn an executed action into a retry.
    try:
        base = root / "execution-memory"
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        db = sqlite3.connect(base / "steps.sqlite3", timeout=0.025)
        try:
            prepare_patterns(db)
            db.execute("delete from patterns where updated<?", (int(time.time()) - 30 * 86400,))
            pattern(db, app, steps, ok, started)
        finally:
            db.close()
    except (sqlite3.Error, OSError):
        return False
    return True


def observed_lookup(app, role, started, route="controls"):
    """Record a unique observed label, never its text or an action to replay."""
    hint = {"Tab": "tab", "RadioButton": "tab", "Button": "button",
            "StaticText": "text", "Heading": "text", "TextField": "field",
            "TextArea": "field"}.get(role)
    if not hint:
        return False
    try:
        base = root / "execution-memory"
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        db = sqlite3.connect(base / "steps.sqlite3", timeout=0.1)
        try:
            prepare_learning(db)
            remember(db, app, lookup_kind("navigation", hint), route, True, started)
        finally:
            db.close()
        return True
    except (sqlite3.Error, OSError):
        return False


def familiar_tab(app):
    """Prior success can skip a redundant launch check, never the live tab check."""
    path = root / "execution-memory/steps.sqlite3"
    try:
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.1)
        try:
            return db.execute(
                "select 1 from routes where app=? and kind='navigation:tab' "
                "and route='controls' and updated>=?",
                (app, int(time.time()) - 30 * 86400),
            ).fetchone() is not None
        finally:
            db.close()
    except (sqlite3.Error, OSError):
        return False


def stats(db, app):
    def rows(sql):
        return [dict(r) for r in db.execute(sql, (app,))]

    return dict(
        preferred=rows("select kind,route from routes where app=?"),
        methods=rows(
            """select kind,route,count(*) attempts,sum(hit) hits,round(avg(case when hit then ms end)) success_ms
        from trials where app=? group by kind,route"""
        ),
        sequences=rows(
            """select steps,count(*) attempts,sum(ok) successes,round(avg(ms)) avg_ms
        from patterns where app=? group by steps order by max(rowid) desc limit 10"""
        ),
        trend=rows(
            """select date(updated,'unixepoch') utc_day,kind,route,count(*) attempts,sum(hit) hits,round(avg(ms)) avg_ms
        from trials where app=? group by utc_day,kind,route order by utc_day desc limit 60"""
        ),
    )


def assist(api, base, op, *args):
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(base / "steps.sqlite3", timeout=4)
    db.row_factory = sqlite3.Row
    db.execute("pragma secure_delete=on")
    db.executescript(
        """
    create table if not exists tasks(id text primary key,app text,kind text,stage text,route text,updated integer);
    create table if not exists routes(app text,kind text,route text,updated integer,primary key(app,kind));
    """
    )
    now = int(time.time())

    def require(ok, msg):
        if not ok:
            raise ValueError(msg)

    def one(sql, *bind):
        r = db.execute(sql, bind).fetchone()
        return dict(r) if r else None

    def status(k):
        t = one("select * from tasks where id=?", k)
        require(t, "No current task")
        return t

    def save(k, stage, route):
        db.execute(
            "update tasks set stage=?,route=?,updated=? where id=?", (stage, route, now, k)
        )
        db.commit()

    try:
        db.execute("delete from tasks where updated<?", (now - 7 * 86400,))
        db.execute("delete from routes where updated<?", (now - 30 * 86400,))
        db.commit()
        prepare_learning(db)
        if op == "stats":
            (app,) = args
            return stats(db, app)
        if op == "recent":
            return [
                dict(r)
                for r in db.execute(
                    "select * from tasks where stage!='done' order by updated desc limit 8"
                )
            ]
        if op == "forget":
            (app,) = args
            if db.execute("select 1 from sqlite_master where name='path_samples'").fetchone():
                db.execute("delete from path_samples where app=?", (app,))
            if db.execute("select 1 from sqlite_master where name='path_events'").fetchone():
                db.execute("delete from path_events where app=?", (app,))
            for table in ("tasks", "routes", "trials", "patterns"):
                db.execute("delete from " + table + " where app=?", (app,))
            db.commit()
            return {"cleared": True}
        if op == "status":
            (k,) = args
            return status(k)
        if op == "mark":
            k, stage = args
            t = status(k)
            require(
                stage in ("verified", "blocked", "drafted", "uncertain", "done"),
                "Unknown stage",
            )
            require(
                t["stage"] != "done" and (t["stage"] != "uncertain" or stage == "done"),
                "Review outcome manually. Never replay",
            )
            if stage == "verified":
                require(
                    t["stage"] == "inspect" and t["route"] in ("visual", "controls"),
                    "No candidate",
                )
                db.execute(
                    "insert or replace into routes values(?,?,?,?)",
                    (t["app"], t["kind"], t["route"], now),
                )
            if stage == "blocked":
                db.execute(
                    "delete from routes where app=? and kind=? and route=?",
                    (t["app"], t["kind"], t["route"]),
                )
            save(k, stage, t["route"])
            return status(k)
        if op == "start":
            require(len(args) in (2, 3), "Expected APP KIND [TARGET]")
            app = args[0]
            kind = lookup_kind(*args[1:])
            require(
                app in api["apps"](),
                "Unknown app or task type",
            )
            k = uuid.uuid4().hex[:14]
        elif op == "resume":
            (k,) = args
            t = status(k)
            require(
                t["stage"] in ("started", "inspect", "blocked", "verified"),
                "Review current state without replay",
            )
            app, kind = t["app"], t["kind"]
        else:
            raise ValueError("Unknown assist operation")
        q = sys.stdin.buffer.read(1024).decode("utf8")
        require(
            q.isprintable() and q.strip() and len(q) <= 100, "Pass a short UI label via stdin"
        )
        if op == "start":
            db.execute(
                "insert into tasks values(?,?,?,?,?,?)", (k, app, kind, "started", "", now)
            )
            db.commit()
        steps = []

        def call(action, *params):
            steps.append(action)
            return api["main"](action, app, *params)

        try:
            if op == "start" and not api["same"](api["front"](), api["apps"]()[app]):
                call("open")
            f = api["frame"](app)

            def check():
                require(api["frame"](app)["ref"] == f["ref"], "Focus or window changed")

            routes = ordered_routes(db, app, kind)
            for route in routes:
                attempt = time.monotonic()
                check()
                if route == "controls":
                    hits = call("list", q)
                    check()
                    if not hits:
                        remember(db, app, kind, route, False, attempt)
                        continue
                    evidence = {"matches": hits[:8], "count": len(hits)}
                else:
                    pic = call("look")
                    check()
                    matches = [
                        l for l in pic.get("lines", []) if api["norm"](q) in api["norm"](l[0])
                    ]
                    pic["lines"] = matches[:8]
                    if not matches:
                        if (
                            pic.get("geometry_verified")
                            and pic.get("window_id") == f.get("id")
                            and not pic.get("ocr_unavailable")
                        ):
                            remember(db, app, kind, route, False, attempt)
                        if route == routes[0]:
                            continue
                    evidence = {"view": pic, "count": len(matches)}
                learned = False
                if (
                    route == "controls"
                    and len(hits) == 1
                    and api["norm"](hits[0][2]) == api["norm"](q)
                ):
                    learned = call("list", q) == hits
                    check()
                elif (
                    route == "visual"
                    and len(matches) == 1
                    and pic.get("geometry_verified")
                    and not pic.get("ocr_unavailable")
                    and pic.get("window_id") == f.get("id")
                    and matches[0][3] >= 0.85
                    and api["norm"](matches[0][0]) == api["norm"](q)
                ):
                    again = call("ocr")
                    exact = [l for l in again["lines"] if api["norm"](l[0]) == api["norm"](q)]
                    learned = (
                        again.get("ref") == f["ref"]
                        and len(exact) == 1
                        and exact[0][3] >= 0.85
                        and all(abs(exact[0][i] - matches[0][i]) <= 4 for i in (1, 2))
                    )
                    check()
                if learned:
                    remember(db, app, kind, route, True, attempt)
                evidence["route_learned"] = learned
                save(k, "inspect", route)
                return dict(task=status(k), steps=steps, verified=False, **evidence)
            save(k, "blocked", "")
        except Exception:
            save(k, "blocked", "")
            raise ValueError("Stopped. Check focus and inspect task " + k + " before resuming")
        return dict(task=status(k), steps=steps, verified=False)
    finally:
        db.close()


def search_focus_hint(base):
    """Use only recent input evidence. The native helper checks the running version."""
    try:
        path = base / "steps.sqlite3"
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.1)
        try:
            row = db.execute(
                "select kind, route, ms from trials where app='WhatsApp' and kind glob 'focus/*' "
                "and hit=1 and updated>=? order by updated desc,rowid desc limit 1",
                (int(time.time()) - 86400,),
            ).fetchone()
            if row and row[1] in ("app", "dual") and isinstance(row[2], int):
                return {
                    "DP_SEARCH_VERSION": row[0][6:],
                    "DP_SEARCH_ROUTE": row[1],
                    "DP_SEARCH_MS": str(row[2]),
                }
        finally:
            db.close()
    except (sqlite3.Error, OSError):
        pass
    return {}


def record_search_focus(base, state, started):
    """Measure the focus route only. This says nothing about matching a contact."""
    version = state.get("app_version", "")
    route = state.get("focus_route")
    if (state.get("reused") or state.get("input_verified") is not True
            or route not in ("app", "dual") or not isinstance(version, str)
            or not 0 < len(version) <= 48 or not all(x.isdigit() for x in version.split("."))):
        return False
    try:
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        db = sqlite3.connect(base / "steps.sqlite3", timeout=0.1)
        try:
            prepare_learning(db)
            remember(db, "WhatsApp", "focus/" + version, route, True, started)
        finally:
            db.close()
        return True
    except (sqlite3.Error, OSError):
        return False
