"""Verify single-Mac score provenance without collecting or modifying observations."""

from statistics import mean
from unittest import TestCase

from tools.mac_study import SOURCE, calculate
from tools.protocol import PROFILES, read


class MacStudy(TestCase):
    def test_energy_independent(self):
        source = read(SOURCE)
        view, study = calculate(source)
        for diagnostic in (None, {"watts": {"krate": [99.0], "next-js": [0.0]}}):
            changed = dict(source)
            if diagnostic is None:
                changed.pop("power", None)
            else:
                changed["power"] = diagnostic
            updated, output = calculate(changed)
            self.assertEqual(view, updated)
            self.assertEqual(study["summary"], output["summary"])
            self.assertEqual(study["measurements"], output["measurements"])

    def test_preserved_ratios_and_block_average(self):
        view, study = calculate(read(SOURCE))
        shares = dict(speed=25, memory=20, cpu=15, output=15, graphics=10, io=5, stability=5)
        self.assertEqual(study["weights"], PROFILES["web"]["weights"])
        for name, entry in view["entries"].items():
            rows = [row for row in study["measurements"] if row["tool"] == name]
            for row in rows:
                self.assertEqual(set(shares), set(row["axes"]))
                score = sum(w * row["axes"][axis] for axis, w in shares.items()) / sum(shares.values())
                self.assertAlmostEqual(score, row["index"])
            self.assertAlmostEqual(mean(row["index"] for row in rows), entry["index"])
            self.assertEqual(study["summary"]["index"][name], entry["index"])

    def test_measured_inputs_drive_index(self):
        source = read(SOURCE)
        view, _ = calculate(source)
        row = source["measurements"][0]
        x = row["metrics"]["cold_lcp_ms"]
        loss = 25
        row["metrics"]["cold_lcp_ms"] *= 2
        updated, _ = calculate(source)
        for name, entry in view["entries"].items():
            delta = entry["index"] - updated["entries"][name]["index"]
            expected = loss / 3 * 25 / 95 / source["blocks"] if name == row["tool"] else 0
            self.assertAlmostEqual(delta, expected)

    def test_no_partial_or_unverified_scores(self):
        for key, value in (("failed", ["deep-link"]), ("index", 200), ("metrics", {})):
            source = read(SOURCE)
            source["measurements"][0][key] = value
            with self.assertRaises(ValueError):
                calculate(source)

    def test_balanced_complete_roster(self):
        source = read(SOURCE)
        view, study = calculate(source)
        ids = set(source["artifacts"])
        self.assertEqual(len(ids), 7)
        self.assertEqual(set(view["entries"]), ids)
        self.assertEqual(len(study["pairs"]), len(ids) * (len(ids)-1) // 2)
        for scores in study["summary"].values():
            self.assertEqual(set(scores), ids)
        for broken in ("missing", "duplicate", "order", "schedule", "version"):
            source = read(SOURCE)
            if broken == "missing":
                source["measurements"].pop()
            elif broken == "duplicate":
                source["measurements"][1] = source["measurements"][0]
            elif broken == "schedule":
                del source["order"]
            elif broken == "order":
                source["order"][1] = source["order"][0]
            else:
                source["versions"].pop(next(iter(ids)))
            with self.assertRaises(ValueError):
                calculate(source)

    def test_rescoring_preserves_evidence(self):
        source = read(SOURCE)
        view, study = calculate(source)
        self.assertEqual(study["collection_version"], "0.7.0")
        self.assertEqual(study["scoring_version"], "0.9.0")
        for row in source["measurements"]:
            saved = next(r for r in study["measurements"] if (r["tool"], r["block"]) == (row["tool"], row["block"]))
            self.assertEqual(row["metrics"], saved["metrics"])
            self.assertAlmostEqual(saved["index"], sum(saved["axes"][k]*w/100 for k,w in study["weights"].items()))
        self.assertEqual(study["plan_digest"], source["plan_digest"])
        self.assertEqual(view["version"], study["scoring_version"])

    def test_prior_study_stays_separate(self):
        view, study = calculate(read(SOURCE.with_name("2026-12-29.json")))
        self.assertEqual(set(view["entries"]), {"krate", "next-js"})
        self.assertEqual(len(study["measurements"]), 20)
