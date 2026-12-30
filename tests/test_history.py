"""Offline contract tests. Never run entrants, call external services or write studies."""

from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from tools import assets, build, protocol, results, study
from tools.scripts.index import prepare


class History(TestCase):
    def setUp(self):
        self.by_id = {t["id"]: t for t in build.load("data/roster.json")["tools"]}
        self.metrics = {m["name"]: m["reference"] for m in protocol.measures(protocol.PROFILES["web"])}

    def example(self, day=1):
        return {
            "track": "web",
            "date": f"2026-11-{day:02d}",
            "version": protocol.REG["version"],
            "hardware": "Desktop",
            "os_arch": "Linux arm64",
            "environment": "Local",
            "mode": "SSR",
            "scale": "medium",
            "plan": protocol.digest(day),
            "conditions": "1" * 64,
            "reviewer": "Review team",
            "study_size": 6,
            "seed": 123,
            "evidence": "https://github.com/lksslbh/index/tree/main/evidence",
            "entries": {
                name: {
                    "version": f"1.{day}",
                    "configuration": {"toolchain": "C", "deployment": "Node"},
                    "diagnostics": {},
                    "blocks": [{"metrics": self.metrics.copy(), "failed": []} for _ in range(6)],
                }
                for name in ("astro", "next-js")
            },
        }

    def test_standalone_shards_and_legacy_dates(self):
        first, second, third = [self.example(i) for i in (1, 2, 3)]
        paths = {Path("results/web/2026-11-02.json"): [second], Path("results/web/2026-11-03.json"): [third]}
        cohorts = build.read_results(paths, [first], self.by_id)
        self.assertEqual([r["date"] for r in cohorts], [third["date"], second["date"], first["date"]])
        chunks = assets.compile_assets(dict(results=cohorts))
        self.assertEqual(len([key for key in chunks if "/history-" in key]), 1)
        self.assertNotIn('"past"', chunks["results/web/2026-11-01.js"])
        self.assertIn('"count":3', chunks["results/web/2026-11-03.js"])
        self.assertNotIn('"pairs"', chunks["results/web/archive.js"])
        with self.assertRaisesRegex(ValueError, "duplicate study"):
            build.read_results(paths, [second], self.by_id)
        for wrong in ("results/server/2026-11-02.json", "results/web/2026-11-12.json"):
            with self.assertRaisesRegex(ValueError, "wrong shard"):
                results.unpack({Path(wrong): [second]})

    def test_dates_order_and_compatibility(self):
        a, b, c, d = [self.example(i) for i in range(1, 5)]
        c["entries"]["astro"]["configuration"]["deployment"] = "Edge"
        d["hardware"] = "Laptop"
        ordered = build.reviewed_studies([a, c, b, d], self.by_id)
        self.assertEqual([s["date"] for s in ordered], [s["date"] for s in (d, c, b, a)])
        d, c, b, a = ordered
        self.assertEqual(a["entries"]["astro"]["series"], b["entries"]["astro"]["series"])
        self.assertNotEqual(c["entries"]["astro"]["series"], b["entries"]["astro"]["series"])
        self.assertEqual(c["entries"]["next-js"]["series"], b["entries"]["next-js"]["series"])
        self.assertNotEqual(c["series"], d["series"])
        self.assertEqual(a["pairs"][0]["verdict"], "within ±2")
        self.assertEqual(a["pairs"][0]["low"], 0)
        self.assertNotIn("blocks", a["entries"]["astro"])

    def test_invalid_and_duplicate_studies(self):
        a = self.example()
        for change in (
            {"date": "2026-02-30"},
            {"mode": ""},
            {"conditions": "X"},
            {"private": True},
            {"version": "99.0.0"},
            {"evidence": "file:///private"},
            {"os_arch": None},
            {"scale": "undefined"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                build.reviewed_studies([dict(a, **change)], self.by_id)
        for other in (dict(a, date="2026-12-01"), dict(a, plan="2" * 64)):
            with self.assertRaises(ValueError):
                build.reviewed_studies([a, other], self.by_id)
        a["entries"]["astro"]["configuration"]["local_path"] = "scratch"
        with self.assertRaises(ValueError):
            build.public_cohort(a, self.by_id)

    def test_failure_excludes_paired_estimates(self):
        a = self.example()
        a["entries"]["astro"]["blocks"][0]["failed"] = [protocol.PROFILES["web"]["required"][0]]
        result = build.public_cohort(a, self.by_id)
        self.assertEqual(result["pairs"], [])
        self.assertIsNone(result["entries"]["astro"]["index"])
        self.assertTrue(result["entries"]["astro"]["metrics"])

    def test_stale_protocol_is_evidence_only(self):
        source = self.example()
        source["version"] = "0.5.0"
        with self.assertRaises(ValueError):
            build.public_cohort(source, self.by_id)
        archive = build.reviewed_studies([source], self.by_id)[0]
        self.assertTrue(archive["archived"])
        self.assertEqual(archive["evidence"], source["evidence"])
        self.assertEqual(set(archive["entries"]["astro"]), {"version", "configuration", "series"})
        self.assertNotIn("pairs", archive)

    def test_legacy_data_is_isolated(self):
        old = self.example()
        for k in build.STUDY_FIELDS:
            del old[k]
        for entry in old["entries"].values():
            del entry["configuration"]
        a, b = build.reviewed_studies([old, self.example(2)], self.by_id)
        self.assertNotEqual(a["series"], b["series"])
        self.assertNotIn("date", b)

    def test_private_export_round_trip(self):
        raw = self.example()
        plan = prepare("web", list(raw["entries"]))
        plan["scope"] = dict.fromkeys(study.SCOPE, "same")
        plan["scope"]["snapshot_utc"] = "2026-11-01T00:00:00Z"
        plan["inputs"] = dict.fromkeys(study.FILES, "file")
        for e in plan["entrants"]:
            e.update(
                version="1.0",
                toolchain="Node",
                artifact_sha256="5" * 64,
                configuration={"rendering": "Server"},
            )
        study.design(plan)
        bundle = {
            "plan": plan,
            "version": protocol.REG["version"],
            "rules_sha256": "7" * 64,
            "inputs_sha256": dict.fromkeys(study.FILES, "6" * 64),
        }

        def stage():
            with (
                patch.object(study, "validate", return_value=(bundle, {}, None)),
                patch.object(study, "calculate", return_value=(raw["entries"], None)),
                patch.object(study, "write") as write,
            ):
                study.export(
                    Path("."),
                    raw["plan"],
                    Path("private-runs/check.json"),
                    raw["environment"],
                    raw["reviewer"],
                    raw["evidence"],
                    raw["date"],
                )
                return deepcopy(write.call_args.args[1])

        result = stage()
        self.assertEqual(
            result["entries"]["astro"]["configuration"], {"rendering": "Server", "toolchain": "Node"}
        )
        self.assertEqual(result["date"], raw["date"])
        self.assertNotIn("scope", result)
        self.assertEqual(build.public_cohort(result, self.by_id)["entries"]["astro"]["index"], 100)
        plan["scope"]["snapshot_utc"] = "2026-11-02T00:00:00Z"
        self.assertEqual(stage()["conditions"], result["conditions"])
        plan["scope"]["network"] = "Different"
        self.assertNotEqual(stage()["conditions"], result["conditions"])
