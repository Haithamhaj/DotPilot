"""Search outcomes and date interpretation."""

import datetime
import re


def search_level(ok, state):
    if not ok or not isinstance(state, dict) or state.get("input_verified") is not True:
        return "unverified"
    return (
        "result_verified"
        if state.get("verified") is True and state.get("result") == "No results"
        else "input_only"
    )


def date_hint(node, now=None):
    now = now or datetime.datetime.now().astimezone()
    if "dateEpoch" in node:
        dt = datetime.datetime.fromtimestamp(node["dateEpoch"]).astimezone()
        if dt <= now:
            return dict(
                source="system",
                timestamp=dt.isoformat(),
                date=dt.date().isoformat(),
                verified=True,
            )
        return dict(verified=False, reason="future_timestamp")
    label = " ".join(node.get("dateLabel", "").lower().replace("،", ",").split())
    m = re.fullmatch(
        r"(today|yesterday|اليوم|أمس|امس|\d{4}-\d\d-\d\d)(?:,? (?:at )?(\d{1,2}):(\d\d)(?: ?(am|pm|ص|م))?)?",
        label,
    )
    if not m:
        return dict(verified=False, reason="no_attached_date")
    day, h, minute, meridiem = m.groups()
    relative = "-" not in day
    date = (
        now.date() - datetime.timedelta(days=int(day in ("yesterday", "أمس", "امس")))
        if relative
        else datetime.date.fromisoformat(day)
    )
    out = dict(
        source="relative" if relative else "date_label", date=date.isoformat(), verified=False
    )
    if h:
        h = int(h)
        if meridiem:
            if not 1 <= h <= 12:
                return dict(verified=False, reason="invalid_hour")
            h = h % 12 + 12 * int(meridiem in ("pm", "م"))
        stamp = datetime.datetime.combine(date, datetime.time(h, int(minute)))
        out["time"] = stamp.time().isoformat()
        if stamp > now.replace(tzinfo=None):
            return dict(verified=False, reason="future_or_stale_label")
    if date > now.date():
        return dict(verified=False, reason="future_label")
    out["reason"] = (
        "corroborate_relative_label" if relative else "confirm_label_belongs_to_message"
    )
    return out


# Technical codes only. Unknown errors never enter the operation log verbatim.
def search_reason(error):
    return {
        "different existing query": "occupied",
        "not empty": "occupied",
        "unknown field state": "unknown_field",
        "query changed": "query_changed",
        "field changed or not empty": "changed_or_occupied",
        "unverified field": "field_identity",
        "search not focused": "unfocused",
        "focus changed": "focus_changed",
        "system focus mismatch": "focus_conflict",
        "protected input": "protected_input",
        "lost focus": "focus_changed",
        "Escape held": "cancelled",
        "inactive": "inactive",
        "global search not active": "panel_inactive",
        "obscured": "covered",
        "Expected a short single-line query": "invalid_query",
        "query not confirmed, do not retry": "unconfirmed_input",
        "field replaced after input, do not repeat": "replaced_after_input",
        "Accessibility": "permission",
        "Chats required": "chats_required",
        "Media input not empty or unrecognized": "media_occupied_or_unknown",
        "Global Search menu rejected": "menu_rejected",
        "File menu unavailable": "menu_missing",
        "Global Search unavailable or focus changed": "menu_unavailable",
        "TimeoutExpired": "timeout",
        "input changed": "input_changed",
        "sidebar header": "header_missing",
        "results lost": "results_lost",
        "search identity": "identity",
        "panel mismatch": "panel_mismatch",
        "root": "root",
        "split": "split",
        "tab Chats": "chats_tab",
        "tab MediaHub": "media_tab",
        "ambiguous": "ambiguous",
        "press rejected": "press_rejected",
        "No app": "no_app",
        "Search interrupted. Inspect before retrying.": "interrupted",
        "Use globalsearch WhatsApp QUERY": "wrong_target",
    }.get(error, "unclassified")


class SearchFailure(ValueError):
    pass
