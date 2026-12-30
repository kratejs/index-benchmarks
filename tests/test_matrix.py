"""Synthetic blocks and private evidence only. No adapter, browser or workload is invoked."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import campaign, matrix, protocol, study


class Matrix(TestCase):
    def setUp(self):
        self.track = "web"
        self.profile = protocol.PROFILES[self.track]
        self.cells = matrix.grid(self.track)
        self.meta = dict(track=self.track, version=protocol.REG["version"], conditions="fixed",
                         mode="release", scale="medium", date="2026-11-01")
        self.identities = {name: dict(version="1", configuration={}) for name in ("a", "b")}
        self.hardware = {k: k for k in matrix.HOSTS}
        self.counts = {k: 6 if c["platform"] != "Linux" else 12 for k, c in self.cells.items()}
        self.records = {}
        for key, count in self.counts.items():
            metrics = {m["name"]: m["reference"] for m in protocol.measures(self.profile)}
            if key == "linux-arm64-gecko":
                metrics["cold_lcp_ms"] *= 2
            blocks = [dict(metrics=metrics, failed=[]) for _ in range(count)]
            self.records[key] = {name: deepcopy(blocks) for name in self.identities}

    def run_matrix(self):
        return list(matrix.aggregate(self.meta, self.identities, self.records, self.hardware, self.counts, 44))

    def test_equal_platforms_and_paired_draws(self):
        for job in self.records.values():
            for key in self.identities:
                job[key][0]["metrics"]["peak_rss_mib"] *= 2
        results = self.run_matrix()
        self.assertEqual(len(results), 24)
        overall = results[0]
        self.assertAlmostEqual(overall["cells"]["linux-arm64-gecko"]["weight"], 1 / 18)
        self.assertAlmostEqual(overall["cells"]["mac-arm64-gecko"]["weight"], 1 / 9)
        for view in results:
            self.assertAlmostEqual(sum(c["weight"] for c in view["cells"].values()), 1.)
            self.assertEqual((view["pairs"][0]["low"], view["pairs"][0]["high"]), (0, 0))
        row = overall["entries"]["a"]
        self.assertEqual(row["metrics"]["cold_lcp_ms"], 2000)
        self.assertAlmostEqual(row["axes"]["speed"], 100 - 25 / 3 / 18)
        self.assertAlmostEqual(row["index"], protocol.weighted(self.profile, row["axes"]))
        self.assertEqual(overall, self.run_matrix()[0])

    def test_eligibility_requires_all_selected_cells(self):
        self.records["linux-arm64-webkit"]["a"] = "unsupported"
        self.records["win-x64-gecko"]["b"][0]["failed"] = [self.profile["required"][0]]
        results = self.run_matrix()
        overall = results[0]
        self.assertEqual(overall["pairs"], [])
        for name, status in (("a", "unsupported"), ("b", "failed")):
            row = overall["entries"][name]
            self.assertEqual(row["status"], status)
            self.assertIsNone(row["index"])
            self.assertEqual(row["measured"], 11)
            self.assertEqual(row["metrics"], {})
        good = next(r for r in results if r["scope"]["browser"] == "Chromium")
        self.assertEqual(len(good["pairs"]), 1)
        del self.records["win-x64-gecko"]
        with self.assertRaises(ValueError):
            self.run_matrix()

    def test_webkit_requires_a_matching_external_harness(self):
        from tools.scripts.index import prepare

        plan = prepare("web", ["a", "b"])
        plan["scope"]["os_arch"] = "macOS arm64"
        plan["matrix"] = dict(job="mac-arm64-webkit", browser_version="1", unsupported={})
        with self.assertRaisesRegex(ValueError, "Chromium"):
            study.design(plan)


class Import(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runs = self.root / "runs"
        self.runs.mkdir()
        self.track = "runtime"
        self.profile = protocol.PROFILES[self.track]
        campaign.init(self.root / "drafts", self.track, ["node-js", "bun", "deno"])
        self.pins = {}
        for job in matrix.grid(self.track):
            source = self.root / "drafts" / job
            path = source / "draft.json"
            plan = protocol.read(path)
            plan["scope"] = {k: v or "fixed" for k, v in plan["scope"].items()}
            plan["scope"].update(hardware=job, snapshot_utc="2026-11-01T00:00:00Z")
            if job == "linux-arm64":
                plan["matrix"]["unsupported"]["deno"] = "Synthetic exclusion"
                plan["entrants"].pop()
            for item in plan["entrants"]:
                item.update(version="1", toolchain="same", artifact_sha256=protocol.digest([job, item["id"]]))
            for field in study.FILES:
                plan["inputs"][field] = field
                (source / field).write_text(field)
            study.write(path, plan, replace=True)
            self.pins[job] = study.freeze(path, self.runs / job)
        self.manifest = campaign.lock(self.track, self.runs)
        self.pin = protocol.digest(self.manifest)

    def simulate(self, job):
        base = self.runs / job
        data = protocol.read(base / "observations.json")
        (base / "proof").write_text("synthetic")
        for n, row in enumerate(data["rows"]):
            samples = {k: [100] * (v if type(v) is int else int(v[:-1]))
                       for k, v in protocol.sources(self.profile).items()}
            record = dict(plan_sha256=self.pins[job], samples=samples, diagnostics={},
                          checks=dict.fromkeys(protocol.checks(self.profile), True),
                          evidence={"proof": study.file_hash(base / "proof")},
                          **{k: row[k] for k in ("id", "position", "block")})
            row["record"] = f"record-{n}.json"
            study.write(base / row["record"], record)
            row["sha256"] = study.file_hash(base / row["record"])
        study.write(base / "observations.json", data, replace=True)
        return campaign.inspect(base, self.pins[job])[1]

    def test_full_round_trip_and_tampering(self):
        receipts = {job: self.simulate(job) for job in self.pins}
        report = campaign.review(self.manifest, self.pin, self.runs, receipts)
        self.assertEqual(len(report["results"]), 6)
        overall = next(s for s in report["results"] if s["environment"] == "Overall")
        self.assertEqual(overall["entries"]["deno"]["status"], "unsupported")
        self.assertIsNone(overall["entries"]["deno"]["index"])
        self.assertEqual(len(overall["pairs"]), 1)
        self.assertTrue(all(r["entries"]["bun"]["index"] for r in report["results"]))
        with self.assertRaisesRegex(ValueError, "campaign digest"):
            campaign.review(self.manifest, "0" * 64, self.runs, receipts)
        with self.assertRaisesRegex(ValueError, "evidence digest"):
            campaign.review(self.manifest, self.pin, self.runs, dict(receipts, **{"mac-arm64": "1" * 64}))
        (self.runs / "mac-arm64/proof").write_text("changed")
        with self.assertRaisesRegex(ValueError, "evidence"):
            campaign.review(self.manifest, self.pin, self.runs, receipts)

    def test_approved_import_and_static_rebuild(self):
        from tools import build, results, assets

        receipts = {job: self.simulate(job) for job in self.pins}
        report = campaign.review(self.manifest, self.pin, self.runs, receipts)
        destination = (self.root / "data").resolve()

        def approve(source=report, pin=protocol.digest(report), evidence="https://github.com/lksslbh/index/tree/main/evidence"):
            return campaign.import_review(self.manifest, self.pin, self.runs, receipts, source, pin,
                                          "Independent reviewer", evidence, destination)

        altered = deepcopy(report)
        altered["results"][0]["entries"]["bun"]["index"] = 900
        with self.assertRaisesRegex(ValueError, "review digest"):
            approve(altered)
        with self.assertRaisesRegex(ValueError, "verified evidence"):
            approve(altered, protocol.digest(altered))
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            approve(evidence="file:///private")
        self.assertFalse(destination.exists())
        import os
        replace = os.replace

        def fail_second(src, dst):
            if "runtime" in dst.parts:
                raise OSError("write failed")
            replace(src, dst)

        with patch("tools.results.os.replace", side_effect=fail_second), self.assertRaises(OSError):
            approve()
        self.assertFalse(list(destination.rglob("*.json")))
        paths = approve()
        self.assertEqual({str(p) for p in paths}, {"campaigns/2026-11-01.json", "results/runtime/2026-11-01.json"})
        files = results.sources(destination)
        by_id = {item["id"]: item for item in build.load("data/roster.json")["tools"]}
        rebuilt = build.read_results(files, [], by_id)
        for before, after in zip(report["results"], rebuilt, strict=True):
            self.assertEqual(before["plan"], after["plan"])
            self.assertEqual(before["entries"], after["entries"])
            self.assertEqual(before["pairs"], after["pairs"])
            self.assertEqual(after["reviewer"], "Independent reviewer")
        source = "".join((destination / p).read_text() for p in paths)
        for field in ('"pairs"', '"index"', '"receipts"', '"job_sha256"', '"samples"', 'Synthetic exclusion'):
            self.assertNotIn(field, source)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            approve()
        self.assertEqual(results.sources(destination), files)
        mutated = deepcopy(files)
        job = mutated[Path("results/runtime/2026-11-01.json")][0]["records"]["mac-arm64"]
        job["bun"][0]["metrics"]["peak_rss_mib"] = 200
        with self.assertRaisesRegex(ValueError, "block digest"):
            build.read_results(mutated, [], by_id)
        with self.assertRaisesRegex(ValueError, "unmatched"):
            build.read_results({paths[0]: files[paths[0]]}, [], by_id)
        bundle = assets.compile_assets({"results": rebuilt})
        self.assertIn("results/runtime/2026-11-01.js", bundle)
        self.assertNotIn("peak_rss_mib", bundle["snapshot.js"])
        self.assertNotIn('"blocks":[', bundle["results/runtime/2026-11-01.js"])

    def test_partial_return_never_reweights_overall(self):
        (self.runs / "linux-x64").rename(self.root / "absent")
        receipts = {job: self.simulate(job) for job in self.pins if job != "linux-x64"}
        with self.assertRaisesRegex(ValueError, "missing returns"):
            campaign.review(self.manifest, self.pin, self.runs, receipts)
        report = campaign.review(self.manifest, self.pin, self.runs, receipts, partial=True)
        with self.assertRaisesRegex(ValueError, "missing returns"):
            campaign.import_review(self.manifest, self.pin, self.runs, receipts, report, protocol.digest(report),
                                   "Reviewer", "https://github.com/lksslbh/index/tree/main/evidence",
                                   self.root / "data")
        self.assertFalse((self.root / "data").exists())
        rows = {r["environment"]: r["entries"]["bun"] for r in report["results"]}
        self.assertEqual(rows["Overall"]["status"], "untested")
        self.assertIsNone(rows["Overall"]["index"])
        self.assertEqual(sum(row["index"] is not None for row in rows.values()), 3)

    def test_incompatible_frozen_plans(self):
        base = self.runs / "mac-arm64"
        original = protocol.read(base / "plan.json")
        for key in ("mode", "workload", "snapshot_utc"):
            changed = deepcopy(original)
            changed["plan"]["scope"][key] = "2026-11-02T00:00:00Z"
            study.write(base / "plan.json", changed, replace=True)
            study.write(base / "observations.json", study.template(changed), replace=True)
            with self.assertRaisesRegex(ValueError, "incompatible"):
                campaign.lock(self.track, self.runs)
