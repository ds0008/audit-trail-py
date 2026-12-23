# audit-trail-py
Append-only audit logging library with hash-chaining, JSON export and CSV export.

## Query and summarize audit records

The standard-library helpers in `audit_reports.py` accept an iterable of
JSON-compatible mappings with string actors, actions and timestamps.

```python
from audit_reports import export_csv, export_json, filter_entries, summarize

rows = [{"index": 4, "timestamp": "2026-01-02T06:00:00+06:00",
         "actor": "Ada", "action": "write", "prev_hash": "h3", "hash": "h4"}]
window = {"since": "2026-01-02T00:00:00Z", "actor": "Ada"}
assert list(filter_entries(rows, **window)) == rows
assert summarize(rows, **window) == {"by_actor": {"Ada": 1}, "by_action": {"write": 1}}
print(export_json(rows, **window))
```

All four helpers combine optional exact `actor` and `action` matches with
inclusive `since` and `until` bounds. Use ISO 8601 timestamps with Z or a UTC
offset, or timezone-aware datetime objects for bounds. Invalid or reversed
bounds raise ValueError when the query runs.

Filtering yields original records in input order. Treat them as read-only.
JSON export sorts object keys and retains original indices, hashes and other
fields. A filtered report can contain gaps and does not verify the chain.
Summaries count each actor and action separately in one pass.

## Export a CSV report

```python
with open("report.csv", "w", encoding="utf-8", newline="") as output:
    output.write(export_csv(rows, **window))
```

The header is always `index,timestamp,actor,action,prev_hash,hash`, even
when no records match. Extra fields are omitted. Rows use CRLF endings.
After filtering, the exporter prefixes formula-like text and fields starting
with a tab or line break with an apostrophe to reduce spreadsheet formula
risk. Use JSON when you need the original values.

Run the tests with `python3 -m unittest -v`.
