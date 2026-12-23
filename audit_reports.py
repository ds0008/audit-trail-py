"""Read-only reports for iterables of JSON-compatible audit records."""

import csv
import io
import json
from collections import Counter
from datetime import datetime


def _instant(value):
    if isinstance(value, str):
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Expected a timestamp with a UTC offset")
    return value


def filter_entries(entries, *, actor=None, action=None, since=None, until=None):
    """Yield original records in input order, including both time boundaries."""
    start = _instant(since) if since is not None else None
    end = _instant(until) if until is not None else None
    if start is not None and end is not None and start > end:
        raise ValueError("since must not be later than until")

    for entry in entries:
        if actor is not None and entry["actor"] != actor:
            continue
        if action is not None and entry["action"] != action:
            continue
        if start is not None or end is not None:
            timestamp = _instant(entry["timestamp"])
            if start is not None and timestamp < start:
                continue
            if end is not None and timestamp > end:
                continue
        yield entry


def export_json(entries, **filters):
    """Serialize matches without renumbering or recalculating chain fields."""
    rows = [dict(entry) for entry in filter_entries(entries, **filters)]
    return json.dumps(rows, sort_keys=True, allow_nan=False)


_CSV_COLUMNS = ("index", "timestamp", "actor", "action", "prev_hash", "hash")


def _csv_cell(value):
    # CSV quoting protects field boundaries, not spreadsheet interpretation.
    if isinstance(value, str):
        start = value.lstrip().lstrip("\ufeff").lstrip()
        if value.startswith(("\t", "\r", "\n")) or start.startswith(
            ("=", "+", "-", "@", "＝", "＋", "－", "＠")
        ):
            return "'" + value
    return value


def export_csv(entries, **filters):
    """Return a fixed-column CSV report, including a header for empty results."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(_CSV_COLUMNS)
    for entry in filter_entries(entries, **filters):
        writer.writerow(_csv_cell(entry[key]) for key in _CSV_COLUMNS)
    return output.getvalue()


def summarize(entries, **filters):
    """Count matching records by actor and by action in one pass."""
    actors = Counter()
    actions = Counter()
    for entry in filter_entries(entries, **filters):
        actors[entry["actor"]] += 1
        actions[entry["action"]] += 1
    return {"by_actor": dict(actors), "by_action": dict(actions)}
