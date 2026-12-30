"""Mathematical identities, input rejection and launch boundaries. No jobs or output files."""

import ast
import contextlib
import io
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from tools import build, collect, protocol as rules, study
from tools.drivers import contract, run
from tools.scripts import index


class IndexRules(TestCase):
    def test_log_scale(self):
        rules.validate_registry()
        for profile in rules.PROFILES.values():
            for m in rules.measures(profile):
                anchor, shift = m["reference"], m["offset"]
                self.assertEqual(rules.points(m, anchor), 100)
                if shift:
                    self.assertGreater(rules.points(m, 0), 100)
                else:
                    with self.assertRaises(ValueError):
                        rules.points(m, 0)
                previous = None
                for exponent in (-20, -3, -1, 0, 1, 3, 20):
                    multiple = 2**exponent
                    x = (anchor + shift) * (multiple if m["stat"] == "rate" else 1 / multiple) - shift
                    if x < 0:
                        continue
                    score = rules.points(m, x)
                    self.assertAlmostEqual(score, 100 + 25 * exponent)
                    if previous is not None:
                        self.assertGreater(score, previous)
                    previous = score

    def test_weighted_identity(self):
        for p in rules.PROFILES.values():
            for constant in (-100, 0, 25, 50, 75, 100, 200):
                self.assertEqual(rules.weighted(p, dict.fromkeys(p["weights"], constant)), constant)
            for invalid in (True, None, float("nan"), float("inf")):
                with self.assertRaises(ValueError):
                    rules.weighted(p, dict.fromkeys(p["weights"], invalid))
            for axis, share in p["weights"].items():
                self.assertAlmostEqual(rules.weighted(p, dict.fromkeys(p["weights"], 0) | {axis: 100}), share)
            for extra in ("quality", "functionality", "stars", "cost", "maintainability"):
                with self.assertRaises(ValueError):
                    rules.weighted(p, dict.fromkeys(p["weights"], 100) | {extra: 100})

    def test_invalid_values(self):
        for p in rules.PROFILES.values():
            for v in [float("nan"), float("inf"), -1, True, "", None]:
                with self.assertRaises(ValueError):
                    rules.points(rules.measures(p)[0], v)
            with self.assertRaises(ValueError):
                rules.validate_series(p, {})
            with self.assertRaises(ValueError):
                rules.validate_metrics(p, {})
            with self.assertRaises(ValueError):
                rules.summarize(p, [])

    def test_registry_is_self_contained(self):
        self.assertEqual(set(run.DRIVERS), set(rules.PROFILES))
        self.assertEqual(set(contract.KEYS), set(run.DRIVERS))
        for k, p in rules.PROFILES.items():
            raw = rules.sources(p)
            self.assertNotIn("net_joules", raw)
            self.assertNotIn("energy", p["weights"])
            self.assertNotIn("meter", contract.blank_adapter(k)["options"])
            self.assertNotIn("meter", study.SCOPE)
            anchors = {m["name"]: m["reference"] for m in rules.measures(p)}
            result, totals = rules.summarize(p, [{"metrics": anchors, "failed": []}])
            self.assertEqual(result["index"], 100)
            self.assertEqual(totals, [100])
            with self.assertRaises(ValueError):
                rules.axes(p, dict(anchors, energy_j=1))
            self.assertTrue(
                {"cold_ms", "warm_ms", "rss_mib", "release_bytes", "cpu_ms"} <= set(raw)
            )
            self.assertEqual("frames_ms" in raw, k in ("web", "native"))
            self.assertEqual("idle_mib" in raw, k in ("engine", "native"))
            self.assertEqual("traffic_bytes" in raw, k != "engine")
            self.assertEqual("repeat_ms" in raw, k in ("web", "tooling"))
            self.assertEqual("graphics" in p["weights"], k in ("web", "native"))
            self.assertEqual("io" in p["weights"], k != "engine")

    def test_diagnostic_references(self):
        for source in (rules.ROOT / "tools/drivers").glob("*.py"):
            tree = ast.parse(source.read_text())
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "extra"
                    and isinstance(node.args[0], ast.Constant)
                ):
                    self.assertIn(node.args[0].value, rules.HARDWARE)
        self.assertNotIn("Service.latency_p50", study.fields("web"))
        self.assertIn("Service.latency_p50", study.fields("server"))
        with self.assertRaises(ValueError):
            rules.validate_diagnostics("engine", {"Interface.dropped": 0})

    def test_duplicate_keys_and_unknown_forms(self):
        for src in ['{"checks":{},"checks":{}}', '{"score":Infinity}', '{"score":NaN}']:
            with self.assertRaises(ValueError):
                rules.loads(src)

    def test_planning_has_no_execution_path(self):
        with (
            patch("subprocess.Popen", side_effect=AssertionError("attempted execution")),
            patch.object(study, "write", side_effect=AssertionError("attempted write")),
        ):
            for name in [*rules.PROFILES, "catalog"]:
                with self.assertRaises(ValueError):
                    study.design(study.draft(name))
                with (
                    patch("sys.argv", ["index.py", "describe", name]),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    index.main()
            build.snapshot()

    def test_launch_is_explicit(self):
        with patch("subprocess.Popen", side_effect=AssertionError("attempted execution")):
            for extra in ([], ["--exec"], ["--execute=false"]):
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                    index.parser().parse_args(["collect", ".", "--source", ".", "--plan-sha256", "", *extra])
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                index.parser().parse_args(["demo"])
            with self.assertRaises(ValueError):
                collect.command_paths("not an argv array", Path.cwd())

    def test_private_paths(self):
        for name in ("docs/test", "data/results.json", "tools/references/inputs"):
            with self.assertRaises(ValueError):
                study.private_target(rules.ROOT / name)
        with self.assertRaises(ValueError):
            study.relative(rules.ROOT / "docs", "../data/roster.json")
        with self.assertRaises(ValueError):
            study.relative(rules.ROOT, str(rules.ROOT / "README.md"))

    def test_rule_digest_is_stable(self):
        pin = study.rules_digest()
        self.assertTrue(rules.sha(pin))
        self.assertEqual(pin, study.rules_digest())
