"""Rank eligible paths using bounded, app-specific end-to-end observations."""

import sqlite3
import time
from contextlib import closing
from statistics import median

PATHS = ("connector", "background", "local", "web", "native", "visual")
TASKS = {"read", "search", "navigate", "draft", "send", "archive", "extract", "watch"}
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


def record(db, app, task, route, outcome, ms, calls):
    if route not in PATHS or outcome not in ("verified", "failed"):
        raise ValueError("Expected ROUTE verified|failed MS CALLS")
    ms, calls = None if ms == "-" else int(ms), int(calls)
    if not ((ms is None or 0 < ms <= 86400000) and 0 < calls <= 10000):
        raise ValueError("Invalid timing or call count")
    now = int(time.time())
    with db:
        schema(db)
        db.execute("DELETE FROM path_samples WHERE updated<?", (now - 30 * 86400,))
        db.execute("INSERT INTO path_samples VALUES(?,?,?,?,?,?,?)",
                   (app, task, route, int(outcome == "verified"), ms, calls, now))
        db.execute("""DELETE FROM path_samples WHERE rowid IN (
            SELECT rowid FROM path_samples WHERE app=? AND task=? AND route=?
            ORDER BY updated DESC, rowid DESC LIMIT -1 OFFSET 8)""", (app, task, route))


def rank(db, app, task, options):
    cutoff = int(time.time()) - 30 * 86400
    choices = []
    for route in options:
        rows = db.execute(HISTORY, (app, task, route, cutoff)).fetchall() if db else []
        hits = [(ms, calls) for ok, ms, calls in rows if ok]
        info = dict(use=route, wins=len(hits), n=len(rows))
        if rows and not rows[0][0]:
            continue
        if hits:
            times = [x for x, _ in hits if x is not None]
            if times:
                info["ms"] = int(median(times))
            info["calls"] = median(y for _, y in hits)
        # Smooth sparse results. A single success is a hint, never a guarantee.
        reliability = (len(hits) + 1) / (len(rows) + 2)
        choices.append(((route not in QUIET, -reliability), info))
    if not choices:
        return dict(use=None, why="recheck")
    best = min(key for key, _ in choices)
    peers = [info for key, info in choices if key == best]
    timed = all("ms" in info for info in peers)
    return min(peers, key=lambda info: (
        info["ms"] if timed else 0, info.get("calls", 0), PATHS.index(info["use"])
    ))


def route(base, app, task, *args):
    """Supply only feasible paths. Optionally include one previous observation."""
    if not (1 <= len(app) <= 64 and app[0].isalpha()
            and all(c.isalnum() or c in " ._-" for c in app)) or task not in TASKS:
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
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='path_samples'").fetchone():
                    return rank(db, app, task, options)
    except sqlite3.Error:
        return dict(use=None, why="memory_unavailable")
    return rank(None, app, task, options)
