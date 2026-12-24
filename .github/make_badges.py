"""Write shields.io endpoint files from the test and coverage reports."""

import json
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

tests_report, coverage_report, output = map(Path, sys.argv[1:])

suite = ElementTree.parse(tests_report).getroot().find("testsuite")
failed = int(suite.get("failures")) + int(suite.get("errors"))
passed = int(suite.get("tests")) - failed - int(suite.get("skipped"))
coverage = int(json.loads(coverage_report.read_text())["totals"]["percent_covered"])

badges = {
    "tests": (
        f"{passed} passed" + (f", {failed} failed" if failed else ""),
        "red" if failed else "brightgreen",
    ),
    "coverage": (f"{coverage}%", "brightgreen" if coverage >= 90 else "yellow"),
}
output.mkdir(exist_ok=True)
for label, (message, color) in badges.items():
    badge = {"schemaVersion": 1, "label": label, "message": message, "color": color}
    (output / f"{label}.json").write_text(json.dumps(badge))
