"""Exercise the publication boundary without running a browser or installing packages."""
import csv
import unittest
from collections import Counter
from zipfile import ZipFile

from benchmarks.pilot import sample_deviation
from benchmarks.replay import EVIDENCE, RESULTS
from tools.lab import package, spec
from tools.protocol import ROOT, read
from tools.study import file_hash


class Release(unittest.TestCase):
    def test_frozen_collector(self):
        sources = list(package.source_files())
        with ZipFile(EVIDENCE / "Pilot-evidence.zip") as z:
            for path in sources:
                name = path.relative_to(ROOT).as_posix()
                self.assertEqual(path.read_bytes(), z.read("records/content/" + name), name)

    def test_ledger(self):
        summary = read(RESULTS / "pilot.json")
        self.assertEqual(set(summary["tools"]), set(spec.PACKAGES))
        self.assertEqual(set(summary["workloads"]), set(spec.WORKLOADS))
        with (RESULTS / "turns.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(Counter((r["workload"], r["tool"]) for r in rows),
                         Counter({(k,t):14 for k in spec.WORKLOADS for t in spec.PACKAGES}))
        for task, report in summary["workloads"].items():
            for tool, result in report["results"].items():
                scores = [float(r["index"]) for r in rows if r["tool"] == tool and r["workload"] == task]
                self.assertEqual(sample_deviation(scores), result["sd"])
        self.assertEqual((RESULTS / "web/pilot.js").read_text().strip(),
                         "const pilotData=" + (RESULTS / "pilot.json").read_text().strip() + ";")

    def test_manifest(self):
        for line in (EVIDENCE / "SHA256SUMS.txt").read_text().splitlines():
            checksum, name = line.split("  ")
            matches = [d / name for d in (EVIDENCE, RESULTS) if (d / name).is_file()]
            self.assertEqual(len(matches), 1, name)
            self.assertEqual(file_hash(matches[0]), checksum, name)
