import csv
import io
import json
import unittest
from datetime import datetime, timezone
from types import MappingProxyType

from audit_reports import export_csv, export_json, filter_entries, summarize


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(index=3, timestamp="2026-01-01T23:59:59Z", actor="Ada",
                 action="read", hash="h3", prev_hash="h2"),
            dict(index=4, timestamp="2026-01-02T06:00:00+06:00", actor="Ada",
                 action="write", hash="h4", prev_hash="h3"),
            dict(index=5, timestamp="2026-01-02T00:01:00Z", actor="Ben",
                 action="write", hash="h5", prev_hash="h4"),
        ]

    def test_combined_filters_preserve_original_record(self):
        midnight = datetime(2026, 1, 2, tzinfo=timezone.utc)
        matches = list(filter_entries(self.rows, actor="Ada", action="write",
                                      since=midnight, until="2026-01-02T00:00:00Z"))
        self.assertEqual(matches, [self.rows[1]])
        self.assertIs(matches[0], self.rows[1])

    def test_json_round_trip_and_stable_key_order(self):
        rows = [MappingProxyType(row) for row in self.rows]
        result = export_json(rows, action="write")
        self.assertEqual(json.loads(result), self.rows[1:])
        self.assertEqual(result, json.dumps(self.rows[1:], sort_keys=True))
        self.assertEqual(export_json(reversed(rows), actor="Ada"),
                         json.dumps(self.rows[1::-1], sort_keys=True))

    def test_csv_filters_and_column_order(self):
        header = "index,timestamp,actor,action,prev_hash,hash\r\n"
        midnight = "2026-01-02T00:00:00Z"
        report = export_csv(iter(self.rows), actor="Ada", action="write",
                            since=midnight, until=midnight)
        self.assertEqual(report, header + "4,2026-01-02T06:00:00+06:00,Ada,write,h3,h4\r\n")
        self.assertEqual(export_csv(self.rows, actor="missing"), header)
        with self.assertRaises(ValueError):
            export_csv([], since="invalid")

    def test_csv_quotes_multiline_fields_and_omits_metadata(self):
        name = 'Zoë, "ops"\r\nteam'
        row = dict(self.rows[0], actor=name, metadata="private")
        report = export_csv([self.rows[1], row])
        records = list(csv.DictReader(io.StringIO(report, newline="")))
        self.assertEqual([r["index"] for r in records], ["4", "3"])
        self.assertEqual(records[1]["actor"], name)
        self.assertNotIn("private", report)

    def test_csv_escapes_after_filtering_without_mutating_records(self):
        for prefix in ("=", "+", "-", "@", "\t", "\r", "\n", "  =", "\ufeff+", "＠"):
            with self.subTest(prefix=prefix):
                actor = prefix + "test"
                row = dict(self.rows[0], actor=actor, action="@cmd", prev_hash="-x", hash="+y")
                report = export_csv([MappingProxyType(row)], actor=actor)
                record = next(csv.DictReader(io.StringIO(report, newline="")))
                self.assertEqual(record["actor"], "'" + actor)
                self.assertEqual(record["action"], "'@cmd")
                self.assertEqual(record["prev_hash"], "'-x")
                self.assertEqual(record["hash"], "'+y")
                self.assertEqual(json.loads(export_json([row]))[0]["actor"], actor)

    def test_summary_of_one_shot_stream(self):
        self.assertEqual(summarize(iter(self.rows)), {
            "by_actor": {"Ada": 2, "Ben": 1},
            "by_action": {"write": 2, "read": 1},
        })

    def test_open_ended_windows(self):
        self.assertEqual(summarize(self.rows, since="2026-01-02T00:00:00Z"),
                         {"by_actor": {"Ada": 1, "Ben": 1}, "by_action": {"write": 2}})
        self.assertEqual(summarize(self.rows, until="2026-01-02T00:00:00Z"),
                         {"by_actor": {"Ada": 2}, "by_action": {"read": 1, "write": 1}})

    def test_empty_matches(self):
        self.assertEqual(export_json(self.rows, actor=""), "[]")
        self.assertEqual(summarize(self.rows, action="missing"),
                         {"by_actor": {}, "by_action": {}})

    def test_invalid_windows(self):
        for filters in [dict(since="yesterday"), dict(until="2026-01-02T00:00:00"),
                        dict(since=self.rows[2]["timestamp"], until=self.rows[0]["timestamp"])]:
            with self.subTest(filters=filters), self.assertRaises(ValueError):
                summarize([], **filters)

    def test_bad_record_timestamp(self):
        with self.assertRaises(ValueError):
            export_json([dict(self.rows[0], timestamp="bad")], since=self.rows[0]["timestamp"])
