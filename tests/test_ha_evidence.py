import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maintenance_ha_evidence import CORE, ZIGBEE, SUPPORTING, supporting_urls, compatibility_adapter, parse_compatibility
from autonomous_maintenance import Monitor

HA = CORE + "tradfri/manifest.json"
Z2M = ZIGBEE + "ICPSHC24-30EU-IL-1_ICPSHC24-10EU-IL-2.html"


class CompatibilityTests(unittest.TestCase):
    def test_exact_source_and_domain(self):
        self.assertEqual(compatibility_adapter("https://www.home-assistant.io/integrations/tradfri/"), ("ha-core-evidence", HA))
        self.assertIsNone(compatibility_adapter("https://www.home-assistant.io/integrations/tradfri/?token=x"))
        with self.assertRaises(ValueError):
            parse_compatibility("ha-core-evidence", HA, b'{"domain":"other"}')
        d = parse_compatibility("ha-core-evidence", HA, b'{"domain":"tradfri","iot_class":"local_polling","requirements":["x==1"]}')
        self.assertEqual(d["iot_class"], "local_polling")
        self.assertIn("not-hardware-certification", d["scope"])

    def test_model_not_substring_or_script(self):
        d = parse_compatibility("zigbee-model-evidence", Z2M,
            b"<h1>IKEA ICPSHC24-30EU-IL-1/ICPSHC24-10EU-IL-2</h1>")
        self.assertIn("not-tested-hardware", d["scope"])
        for b in (b"<h1>IKEA ICPSHC24-30EU-IL-1/ICPSHC24-10EU-IL-2X</h1>",
                  b"<script><h1>IKEA ICPSHC24-30EU-IL-1/ICPSHC24-10EU-IL-2</h1></script>"):
            with self.assertRaises(ValueError):
                parse_compatibility("zigbee-model-evidence", Z2M, b)

    def test_curated_supporting_sources(self):
        u = next(iter(SUPPORTING))
        c = {"url": u, "status": "under-review", "reason": "Evidence: " + Z2M + ". https://evil.test/"}
        self.assertEqual(supporting_urls([c]), {Z2M})
        self.assertEqual(supporting_urls([dict(c, status="rejected")]), set())
        self.assertEqual(supporting_urls([dict(c, reason=Z2M + "?token=secret")]), set())

    def test_manifest_change_review(self):
        replies = iter([(200, None, b'{"domain":"tradfri","requirements":["x==1"]}'),
                        (200, None, b'{"domain":"tradfri","requirements":["x==2"]}')])
        m = Monitor({}, fetch=lambda *a: next(replies))
        self.assertEqual(m.get(HA, adapter_kind="ha-core-evidence")[0]["state"], "baseline")
        self.assertEqual(m.get(HA, adapter_kind="ha-core-evidence")[0]["state"], "changed-review")
