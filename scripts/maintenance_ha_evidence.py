"""Review-only integration and exact-model evidence; never assume hardware compatibility."""
import re
import json
from html.parser import HTMLParser
from urllib.parse import urlsplit

CORE = "https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/components/"
ZIGBEE = "https://www.zigbee2mqtt.io/devices/"
# Curated supporting sources already documented in the research queue.
# This is a source-monitoring map, NOT a verified product-to-model mapping.
SUPPORTING = {
    "https://www.ikea.com/in/en/p/tradfri-driver-for-wireless-control-smart-grey-40342662/": (
        "https://www.home-assistant.io/integrations/tradfri/",
        ZIGBEE + "ICPSHC24-30EU-IL-1_ICPSHC24-10EU-IL-2.html",
    ),
}
ACTIVE = {"under-review", "requires-manual-verification", "pending", "approved"}


def supporting_urls(candidates):
    return {u for c in candidates if isinstance(c, dict) and c.get("status") in ACTIVE
            and isinstance(c.get("url"), str) and isinstance(c.get("reason"), str)
            for u in SUPPORTING.get(c["url"], ())
            if re.search(re.escape(u) + r"(?=$|[\s.,;:)])", c["reason"])}


def compatibility_adapter(url):
    try:
        p = urlsplit(url)
        if p.scheme != "https" or p.netloc != p.hostname or p.query or p.fragment:
            return None
        if p.hostname == "www.home-assistant.io":
            m = re.fullmatch(r"/integrations/([a-z][a-z0-9_]{0,63})/?", p.path)
            if m:
                return "ha-core-evidence", CORE + m[1] + "/manifest.json"
        if url.startswith(CORE) and re.fullmatch(r"[a-z][a-z0-9_]{0,63}/manifest\.json", url[len(CORE):]):
            return "ha-core-evidence", url
        if p.hostname == "www.zigbee2mqtt.io" and re.fullmatch(r"/devices/[A-Za-z0-9][A-Za-z0-9._+-]{0,159}\.html", p.path):
            return "zigbee-model-evidence", url
    except (ValueError, TypeError):
        pass
    return None


class Heading(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active = False
        self.ignored = []
        self.headings = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "head"):
            self.ignored.append(tag)
        elif not self.ignored and tag == "h1":
            self.active = True
            self.parts = []

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
        elif tag == "h1" and self.active:
            self.headings.append(" ".join("".join(self.parts).split()))
            self.active = False

    def handle_data(self, data):
        if self.active and not self.ignored:
            self.parts.append(data)


def parse_compatibility(kind, url, body):
    if compatibility_adapter(url) != (kind, url) or len(body) > 1024 * 1024:
        raise ValueError("Unexpected compatibility source")
    if kind == "ha-core-evidence":
        raw = json.loads(body)
        domain = url[len(CORE):].split("/")[0]
        if not isinstance(raw, dict) or raw.get("domain") != domain:
            raise ValueError("Manifest identity mismatch")
        result = {"domain": domain, "scope": "development-branch-integration-not-hardware-certification"}
        for k in ("iot_class", "integration_type", "quality_scale"):
            val = raw.get(k)
            if val is not None and (not isinstance(val, str) or not re.fullmatch(r"[a-z_]{1,64}", val)):
                raise ValueError("Unexpected manifest value")
            result[k] = val
        for k in ("requirements", "dependencies", "after_dependencies"):
            val = raw.get(k, [])
            if not isinstance(val, list) or len(val) > 100 or any(not isinstance(x, str) or
                    len(x) > 256 or any(ord(ch) < 32 or ord(ch) > 126 for ch in x) for x in val):
                raise ValueError("Unexpected manifest list")
            result[k] = sorted(val)
        return result
    model = urlsplit(url).path.rsplit("/", 1)[-1][:-5]
    headings = Heading()
    headings.feed(body.decode("utf-8", errors="strict"))
    headings.close()
    # The documented slash-separated model IDs are represented by underscores
    # in this website's filename. Require exact heading suffix, not substring.
    variants = {model, model.replace("_", "/")}
    matches = [h for h in headings.headings if any(h == v or h.endswith(" " + v) for v in variants)]
    if len(matches) != 1:
        raise ValueError("No exact documented model heading")
    return {"documented_model_key": model, "scope": "zigbee2mqtt-documentation-not-tested-hardware"}
