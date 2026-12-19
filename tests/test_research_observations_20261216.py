"""Validate dated research observations without admitting them to the catalog."""
import csv
import io
import json
import re
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "data" / "research" / "20261216-observations.json"

class ResearchObservations(unittest.TestCase):
    def test_evidence_and_export(self):
        data = json.loads(BATCH.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"field_names", "sources", "records", "notes"})
        fields = data["field_names"]
        self.assertEqual(len(fields), len(set(fields)))
        sources = {}
        for s in data["sources"]:
            self.assertEqual(set(s), {"id", "url", "observed_on", "scope", "kind"})
            self.assertNotIn(s["id"], sources)
            self.assertEqual(urlsplit(s["url"]).scheme, "https")
            self.assertIsNotNone(urlsplit(s["url"]).hostname)
            self.assertIn(s["kind"], ("official", "community"))
            date.fromisoformat(s["observed_on"])
            self.assertTrue(s["scope"])
            sources[s["id"]] = s
        seen = set()
        out = io.StringIO(newline="")
        writer = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
        writer.writerow(["id", "observed_on", "status"] + fields)
        for r in data["records"]:
            self.assertEqual(set(r), {"id", "observed_on", "status", "fields", "evidence", "contradictions"})
            self.assertRegex(r["id"], r"^[a-z0-9][a-z0-9-]*$")
            self.assertNotIn(r["id"], seen)
            seen.add(r["id"])
            self.assertEqual(r["status"], "under-review")
            date.fromisoformat(r["observed_on"])
            self.assertEqual(set(r["fields"]), set(fields))
            known = {k for k, v in r["fields"].items() if v is not None}
            self.assertEqual(set(r["evidence"]), known)
            for key in known:
                value = r["fields"][key]
                self.assertIn(type(value), (str, int, bool))
                self.assertFalse(isinstance(value, str) and (not value.strip() or value.lstrip().startswith(("=", "+", "-", "@"))))
                ids = r["evidence"][key]
                self.assertTrue(ids)
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(set(ids) <= set(sources))
            for c in r["contradictions"]:
                self.assertEqual(set(c), {"field", "value", "source_id", "context"})
                self.assertIn(c["field"], known)
                self.assertIn(c["source_id"], sources)
                self.assertNotEqual(c["value"], r["fields"][c["field"]])
                self.assertTrue(c["context"])
            writer.writerow([r["id"], r["observed_on"], r["status"]] + [str(r["fields"][k]).lower() if isinstance(r["fields"][k], bool) else r["fields"][k] for k in fields])
        self.assertTrue(seen)
        self.assertEqual(out.getvalue(), BATCH.with_suffix(".csv").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
