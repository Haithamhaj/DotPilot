"""Rank eligible paths using bounded, app-specific end-to-end observations."""

import re
import sqlite3
import time
from contextlib import closing
from statistics import median

PATHS = ("connector", "background", "local", "web", "native", "visual", "computer")
TASKS = {"read", "search", "navigate", "draft", "send", "archive", "extract", "watch",
         "schedule", "create", "update"}
QUIET = {"connector", "background", "local"}
HISTORY = """
    SELECT ok, ms, calls FROM path_samples
    WHERE app=? AND task=? AND route=? AND updated>=?
    ORDER BY updated DESC, rowid DESC LIMIT 8
"""


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS path_samples(
        app TEXT, task TEXT, route TEXT, ok INTEGER,
        ms INTEGER, calls INTEGER, updated INTEGER)""")
    db.execute("""CREATE INDEX IF NOT EXISTS path_lookup
        ON path_samples(app, task, route, updated)""")
    db.execute("CREATE INDEX IF NOT EXISTS path_age ON path_samples(updated)")


def valid_key(app, task):
    return (1 <= len(app) <= 64 and app[0].isalpha() and task in TASKS
            and all(c.isalnum() or c in " ._-" for c in app))


def learn(base, payload):
    """Accept one pending outcome without coupling the next command to storage."""
    try:
        event, app, task, path, outcome, ms, calls = payload.split(":")
        if not re.fullmatch(r"[a-f0-9]{12,32}", event) or not valid_key(app, task):
            return False
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(base / "steps.sqlite3", timeout=0.025)) as db:
            return record(db, app, task, path, outcome, ms, calls, event=event)
    except (OSError, sqlite3.Error, ValueError, OverflowError):
        return False


def record(db, app, task, route, outcome, ms, calls, *, event=None):
    first, sep, last = route.partition(">")
    if sep:
        if first not in PATHS or first == last or outcome != "verified" or not event:
            raise ValueError("Expected a failed path and a distinct verified alternative")
        route = last
    if route not in PATHS or outcome not in ("verified", "failed"):
        raise ValueError("Expected ROUTE verified|failed MS CALLS")
    ms = None if ms == "-" else int(ms)
    calls = None if calls == "-" else int(calls)
    if not ((ms is None or 0 < ms <= 86400000) and (calls is None or 0 < calls <= 10000)):
        raise ValueError("Invalid timing or call count")
    now = int(time.time())
    with db:
        schema(db)
        if event:
            db.execute("""CREATE TABLE IF NOT EXISTS path_events(
                id TEXT PRIMARY KEY, app TEXT, updated INTEGER)""")
            db.execute("CREATE INDEX IF NOT EXISTS event_age ON path_events(updated)")
            db.execute("DELETE FROM path_events WHERE updated<?", (now - 30 * 86400,))
            inserted = db.execute("INSERT OR IGNORE INTO path_events VALUES(?,?,?)",
                                  (event, app, now))
            if not inserted.rowcount:
                return True
        db.execute("DELETE FROM path_samples WHERE updated<?", (now - 30 * 86400,))
        # Both observations share a transaction and one idempotency key.
        samples = [(route, int(outcome == "verified"), ms, calls)]
        if sep:
            samples.append((first, 0, None, None))
        for method, hit, elapsed, count in samples:
            db.execute("INSERT INTO path_samples VALUES(?,?,?,?,?,?,?)",
                       (app, task, method, hit, elapsed, count, now))
            db.execute("""DELETE FROM path_samples WHERE rowid IN (
                SELECT rowid FROM path_samples WHERE app=? AND task=? AND route=?
                ORDER BY updated DESC, rowid DESC LIMIT -1 OFFSET 8)""", (app, task, method))
    return True


# Match only verified local operations. Never turn a recipe into executable input.
def classify(steps):
    if steps in ("info", "prepare", "background", "background-tab"):
        return {"info": ("read", "local"), "prepare": ("draft", "native"),
                "background": ("read", "background"),
                "background-tab": ("navigate", "background")}[steps]
    ops = steps.split(" > ")
    if len(ops) > 6:
        return None
    if set(ops) == {"batch/background"}:
        return "read", "background"
    if ops[0] == "batch/open" and len(ops) > 1 and set(ops[1:]) <= {
        "batch/tab", "batch/read", "batch/find"
    }:
        return ("navigate" if "batch/tab" in ops else "read"), "native"
    return None


def recipe(db, app, task, path, cutoff):
    if path not in {"native", "background", "local"} or not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name='pattern_recent'"
    ).fetchone():
        return None
    rows = db.execute("""SELECT steps, ok FROM patterns
        WHERE app=? AND updated>=? ORDER BY updated DESC, rowid DESC LIMIT 40""",
        (app, cutoff))
    counts = {}
    blocked = set()
    for steps, ok in rows:
        if steps in blocked or classify(steps) != (task, path):
            continue
        if not ok:
            blocked.add(steps)
        else:
            counts[steps] = counts.get(steps, 0) + 1
            if counts[steps] == 2:
                return steps.replace("batch/", "").replace(" > ", "+")
    return None


def rank(db, app, task, options):
    cutoff = int(time.time()) - 30 * 86400
    choices = []
    has_history = db and db.execute(
        "SELECT 1 FROM sqlite_master WHERE name='path_samples'"
    ).fetchone()
    for route in options:
        rows = db.execute(HISTORY, (app, task, route, cutoff)).fetchall() if has_history else []
        hits = [(ms, calls) for ok, ms, calls in rows if ok]
        info = dict(use=route, wins=len(hits), n=len(rows))
        if rows and not rows[0][0]:
            info["last_failed"] = True
        if hits:
            times = [x for x, _ in hits if x is not None]
            if times:
                info["ms"] = median(times)
                info["timed"] = len(times)
            counts = [y for _, y in hits if y is not None]
            if counts:
                info["calls"] = median(counts)
        choices.append(info)

    eligible = [c for c in choices if not c.get("last_failed")]
    if not eligible:
        return dict(use=None, why="recheck")
    if len(choices) == 1:
        best_hint = choices[0]
    else:
        # Equal measurements stay tied. A missing measurement is never a zero.
        evidence = {c["use"]: {k: v for k, v in c.items() if k != "use"}
                    for c in sorted(choices, key=lambda x: x["use"])}
        measured = [c for c in eligible if "ms" in c]
        if len(eligible) == 1:
            winner, why = eligible[0], "only_remaining"
        elif len(measured) < 2:
            return dict(use=None, why="insufficient_time", paths=evidence)
        else:
            fastest = min(c["ms"] for c in measured)
            leaders = [c for c in measured if c["ms"] == fastest]
            if len(leaders) != 1:
                return dict(use=None, why="tie", paths=evidence)
            winner, why = leaders[0], "fastest_measured"
        best_hint = dict(use=winner["use"], why=why, paths=evidence)
    if db:
        steps = recipe(db, app, task, best_hint["use"], cutoff)
        if steps:
            best_hint["steps"] = steps
    return best_hint


def route(base, app, task, *args):
    """Supply only feasible paths. Optionally include one previous observation."""
    if not valid_key(app, task):
        raise ValueError("Use an app name and supported task")
    args = list(args)
    previous = None
    if "--last" in args:
        i = args.index("--last")
        args, previous = args[:i], args[i + 1:]
        if len(previous) != 4:
            raise ValueError("Expected --last ROUTE verified|failed MS CALLS")
    busy = "--busy" in args
    options = set(args) - {"--busy"}
    if not options or not options.issubset(PATHS):
        raise ValueError("Supply eligible paths")
    if busy:
        options &= QUIET
    path = base / "steps.sqlite3"
    try:
        if previous:
            base.mkdir(mode=0o700, parents=True, exist_ok=True)
            with closing(sqlite3.connect(path, timeout=0.05)) as db:
                record(db, app, task, *previous)
                return rank(db, app, task, options)
        if path.exists():
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.05)) as db:
                return rank(db, app, task, options)
    except sqlite3.Error:
        return dict(use=None, why="memory_unavailable")
    return rank(None, app, task, options)
