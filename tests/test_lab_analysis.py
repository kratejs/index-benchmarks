"""Reproducibility, mathematical identities and edge cases for the web suite."""

import math
import random
import statistics
from collections import Counter
from itertools import combinations, pairwise, permutations, product
from unittest import TestCase

from tools.lab import analysis, history, spec, study
from tools.lab.cli import compare
from tools.protocol import points


def trials(scores, sessions=1):
    """Artificial axes for unit tests only. Never write measured evidence."""
    rows = []
    for block, values in enumerate(scores):
        for i, value in enumerate(values):
            axes = dict.fromkeys(spec.WEIGHTS, float(value))
            rows.append(
                dict(
                    session=block * sessions // len(scores) + 1,
                    block=block % (len(scores) // sessions) + 1,
                    tool=chr(97 + i),
                    metrics={"foo": value, "bar": -value, "constant": 6},
                    axes=axes,
                    failed=[],
                )
            )
    return rows


class Logarithmic(TestCase):
    def test_every_metric_on_same_scale(self):
        for task in spec.WORKLOADS:
            definitions = spec.definitions(task)
            self.assertEqual(set(definitions), set(spec.WEIGHTS))
            metrics = {k: ref for group in definitions.values() for k, (ref, offset) in group.items()}
            self.assertEqual(len(metrics), 15 if task == "dynamic" else 12)
            self.assertEqual(spec.total(spec.score(metrics, task)), 100)
            for exp in (-1, 1, 2, 7, 18):
                adjusted = {
                    k: (ref + shift) * 2**exp - shift
                    for group in definitions.values()
                    for k, (ref, shift) in group.items()
                }
                scores = spec.score(adjusted, task)
                self.assertAlmostEqual(spec.total(scores), 100 - 25 * exp)
                for model in spec.SPEC["presets"]:
                    self.assertAlmostEqual(spec.total(scores, spec.weights_for(model)), 100 - 25 * exp)
            with self.assertRaises(ValueError):
                spec.score(metrics | {"unregistered": 1}, task)
            with self.assertRaises(ValueError):
                spec.score({k: v for k, v in metrics.items() if k != "cold_ready_ms"}, task)

    def test_no_capping_or_underflow(self):
        metric = dict(offset=0, reference=1, stat="cost")
        for reading in (5e-324, 1e-30, 1, 1e40, 1e300):
            a = points(metric, reading)
            b = points(dict(metric, stat="rate"), reading)
            self.assertTrue(math.isfinite(a) and math.isfinite(b))
            self.assertAlmostEqual(a + b, 200)
        self.assertLess(points(metric, 2**10), 0)
        self.assertGreater(points(metric, 2**-10), 200)
        for val in (False, -1, 0, float("nan"), float("inf"), None):
            with self.assertRaises(ValueError):
                points(metric, val)

    def test_no_hidden_renormalization(self):
        self.assertEqual(spec.weights_for(), spec.WEIGHTS)
        for bad in [
            dict(spec.WEIGHTS, memory=-1, cpu=31),
            dict(spec.WEIGHTS, cpu=True),
            dict(spec.WEIGHTS, memory=0),
            {},
            "made-up",
            dict(spec.WEIGHTS, server=1),
        ]:
            with self.assertRaises(ValueError):
                spec.weights_for(bad)
        for model in history.presets().values():
            self.assertAlmostEqual(sum(model.values()), 100)
            self.assertEqual(set(model), set(history.presets()["study"]))


class Schedule(TestCase):
    def test_even_and_odd_rosters(self):
        for n in range(2, 10):
            names = list(range(n))
            blocks = spec.cycle_length(n)
            order = spec.rotations(names, 2 * blocks, 17)
            self.assertEqual(order, spec.rotations(names, 2 * blocks, 17))
            for rows in [order[:blocks], order[blocks:]]:
                for position in zip(*rows, strict=True):
                    self.assertEqual(Counter(position), dict.fromkeys(names, blocks // n))
                pairs = Counter((a, b) for row in rows for a, b in pairwise(row))
                self.assertEqual(pairs, dict.fromkeys(permutations(names, 2), blocks // n))
            with self.assertRaises(ValueError):
                spec.rotations(names, blocks - 1, 3)

    def test_balanced_positions_alone_fail(self):
        # A cyclic Latin square balances position but repeats the same neighbour.
        names = list("abcd")
        with self.assertRaisesRegex(ValueError, "carryover"):
            spec.check_order(names, [names[i:] + names[:i] for i in range(4)])

    def test_separate_pilot_precision(self):
        ids = list("abc")
        rows = trials([[100, 102 + (-1) ** i, 104 + i] for i in range(6)])
        size = analysis.plan_size(rows, precision=1)
        self.assertEqual(size["blocks_per_session"] % 6, 0)
        self.assertGreaterEqual(size["sessions"], 3)
        self.assertGreaterEqual(
            size["blocks_per_session"], analysis.plan_size(rows, precision=5)["blocks_per_session"]
        )
        plan = study.design(ids, 394, "study", rows)
        self.assertEqual(len(plan["orders"]), 3)
        longer = study.design(ids, 394, "study", rows, sessions=9)
        self.assertEqual(len(longer["orders"]), 9)
        self.assertEqual(longer["size"]["sessions"], 9)
        self.assertEqual(longer["orders"][:3], plan["orders"])
        for count in (True, 2, 31, 4.0):
            with self.assertRaisesRegex(ValueError, "study sessions"):
                study.design(ids, 394, "study", rows, sessions=count)
        with self.assertRaisesRegex(ValueError, "study sessions"):
            study.design(ids, 394, "pilot", sessions=3)
        for order in plan["orders"]:
            spec.check_order(ids, order)
        self.assertNotEqual(plan["orders"][0], plan["orders"][1])
        with self.assertRaises(ValueError):
            study.design(ids, 97, "study")
        with self.assertRaises(ValueError):
            study.design(ids, 97, "study", rows, precision=0.0001)
        with self.assertRaises(ValueError):
            study.design(ids, 97, "pilot", rows)
        rows[0]["failed"] = ["bad journey"]
        with self.assertRaises(ValueError):
            analysis.plan_size(rows)


def coverage_experiment():
    """All 27 resamples for each simulated three-day pair. Never stored in a study."""
    rng = random.Random(140225)
    schedules = list(product(range(3), repeat=3))
    bootstrap = guarded = 0
    trials = 50_000
    for _ in range(trials):
        x = [rng.gauss(0, 1) for _ in range(3)]
        center = sum(x) / 3
        errors = [abs(center - (x[a] + x[b] + x[c]) / 3) for a, b, c in schedules]
        se = math.sqrt(sum((v - center) ** 2 for v in x) / 6)
        radius = sorted(errors)[math.ceil(0.95 * len(errors)) - 1]
        bootstrap += abs(center) <= radius
        guarded += abs(center) <= max(radius, analysis.critical_t(3) * se)
    return trials, bootstrap, guarded


class MatchedInference(TestCase):
    def test_critical_values_are_two_sided_and_correct_for_the_family(self):
        # For df=1 the distribution is Cauchy. For df=2 its central probability is x/sqrt(2+x²).
        for family in (1, 3, 21, 168):
            p = 1 - 0.05 / family
            self.assertAlmostEqual(analysis.critical_t(2, family), math.tan(p * math.pi / 2), places=7)
            self.assertAlmostEqual(analysis.critical_t(3, family), p * math.sqrt(2 / (1 - p * p)), places=7)
        for n, critical in [(4, 3.182446305), (6, 2.570581836), (11, 2.228138852), (30, 2.045229642)]:
            self.assertAlmostEqual(analysis.critical_t(n), critical, places=7)
        for bad in (1, 0, -1, 3.5, True):
            with self.assertRaises(ValueError):
                analysis.critical_t(bad)

    def test_three_day_false_certainty_is_withheld(self):
        # Differences of 3, 4 and 5 would clear the two-point margin under bootstrap alone.
        rows = trials([[103, 100], [104, 100], [105, 100]], sessions=3)
        data = analysis.analyze(rows, 77, draws=1000)
        pair = data["pairs"][0]
        self.assertGreater(pair["delta"] - pair["bootstrap_radius"], 2)
        self.assertAlmostEqual(pair["low"], 4 - 4.30265273 / math.sqrt(3))
        self.assertEqual(pair["verdict"], "unresolved")
        self.assertEqual(data["entries"]["a"]["rank"]["worst"], 2)
        self.assertEqual(pair["categories"]["cpu"]["verdict"], "unresolved")
        self.assertGreater(pair["categories"]["cpu"]["critical_t"], pair["critical_t"])
        self.assertLess(data["entries"]["a"]["interval"][0], 102)
        # Duplicating every within-session block must never narrow a band.
        repeat = trials([[103, 100]] * 8 + [[104, 100]] * 8 + [[105, 100]] * 8, sessions=3)
        self.assertEqual(analysis.analyze(repeat, 77, draws=1000)["pairs"], data["pairs"])

    def test_normal_three_session_reference_coverage(self):
        trials, bootstrap, guarded = coverage_experiment()
        self.assertLess(bootstrap / trials, 0.72)
        self.assertAlmostEqual(guarded / trials, 0.95, delta=0.005)

    def test_exact_variance_rounding_is_portable_and_order_independent(self):
        # Exact sample variance is 67/3. Python 3.10 and 3.11+ differ in stdev's final bit.
        for samples in permutations([0, 2, 9]):
            self.assertEqual(analysis.describe(samples)["sd"].hex(), "0x1.2e73c3626b90cp+2")
        self.assertEqual(analysis.sample_sd([12, 12]), 0)
        self.assertIsNone(analysis.describe([12])["sd"])

    def test_session_is_the_unit(self):
        rows = trials([[108, 104], [112, 108], [95, 93], [105, 103], [130, 135], [110, 115]], 3)
        result = analysis.analyze(rows, 5, draws=1000)
        self.assertEqual(result["resampling"], "sessions")
        self.assertEqual(result["entries"]["a"]["distribution"]["n"], 3)
        self.assertEqual(result["entries"]["a"]["distribution"]["sd"], 10)
        self.assertAlmostEqual(result["pairs"][0]["paired_sd"], statistics.stdev([4, 2, -5]))
        self.assertEqual(result, analysis.analyze(rows[::-1], 5, draws=1000))
        self.assertEqual(result["pairs"][0]["verdict"], "unresolved")
        self.assertEqual(analysis.analyze(trials([[4, 3], [6, 5]]), 3, draws=1000)["resampling"], "blocks")

    def test_category_bands_reuse_paired_clusters_and_ignore_selected_weights(self):
        rows = trials([[10, 9, 2], [14, 9, 5], [19, 10, 12], [15, 7, 18]], 2)
        for row in rows:
            row["axes"]["memory"] = 1 if row["tool"] == "a" else 3
        weights = spec.weights_for("server")
        result = analysis.analyze(rows, 111, weights=weights, draws=1000)
        first = result["pairs"][0]
        memory = first["categories"]["memory"]
        self.assertEqual(memory["paired_interval"], [-2, -2])
        self.assertEqual(memory["weighted_interval"], [-0.4, -0.4])
        self.assertEqual(first["categories"]["rendering"]["weighted_interval"], [0, 0])
        self.assertEqual(first["categories"]["rendering"]["paired_interval"], [3, 8.5])
        radii = {
            round((axis["high"] - axis["low"]) / (2 * axis["standard_error"]), 8)
            for pair in result["pairs"]
            for axis in pair["categories"].values()
            if axis["standard_error"]
        }
        self.assertEqual(len(radii), 1)
        self.assertEqual(memory["verdict"], "practical tie")

    def test_common_drift_cancels(self):
        data = analysis.analyze(trials([[v, v - 9, v - 9] for v in [1, 5, 27, 40, 20, 501]]), 99, draws=1000)
        self.assertEqual(len(data["pairs"]), 3)
        pair = data["pairs"][0]
        self.assertAlmostEqual(pair["high"] - pair["low"], 0)
        self.assertEqual(pair["verdict"], "ahead")
        self.assertEqual(data["pairs"][-1]["verdict"], "practical tie")
        self.assertEqual(data["entries"]["a"]["rank"]["worst"], 1)
        self.assertEqual(data["entries"]["c"]["rank"]["best"], 2)
        self.assertEqual(data["entries"]["c"]["rank"]["worst"], 3)

    def test_equivalence_requires_whole_interval(self):
        for low, high, expected in [
            (-2, 2, "practical tie"),
            (-3, 0, "unresolved"),
            (1, 20, "unresolved"),
            (3, 7, "ahead"),
            (-8, -3, "behind"),
            (-8, 8, "unresolved"),
        ]:
            self.assertEqual(analysis.verdict(low, high), expected)
        tied = analysis.analyze(trials([[0, 0], [0, 0]]), 45, draws=1000)
        self.assertEqual(tied["entries"]["a"]["rank"]["first_pct"], 50)
        self.assertIsNone(tied["entries"]["a"]["distribution"]["cv_pct"])

    def test_reject_unmatched_data_and_remove_failed_entries(self):
        rows = trials([[5, 20, 7], [1, 9, 2], [3, 4, 6]])
        for invalid in [rows[:-1], rows + [rows[0]], rows[:3]]:
            with self.assertRaises(ValueError):
                analysis.analyze(invalid, 4, draws=1000)
        rows[0]["failed"] = ["mismatch"]
        result = analysis.analyze(rows, 42, draws=1000)
        self.assertNotIn("a", result["entries"])
        self.assertEqual(result["failed"], {"a": ["mismatch"]})
        self.assertEqual(len(result["pairs"]), 1)
        for row in rows:
            row["failed"] = ["missing"]
        self.assertEqual(analysis.analyze(rows, 42, draws=1000)["entries"], {})

    def test_max_error_family_and_sensitivity(self):
        rows = trials([[10, 21, 12, 32], [10, 18, 18, 41], [10, 21, 0, 29], [10, 20, 19, 29]])
        r = analysis.analyze(rows, 29, draws=1000)
        widths = [p["bootstrap_radius"] for p in r["pairs"]]
        self.assertEqual(len(set(widths)), 1)
        self.assertEqual(len(widths), len(list(combinations("abcd", 2))))
        for p in r["pairs"]:
            self.assertAlmostEqual(
                p["high"] - p["low"],
                2 * max(p["bootstrap_radius"], analysis.critical_t(4, 6) * p["standard_error"]),
            )
            self.assertAlmostEqual(p["delta"], sum(p["contributions"].values()))
        self.assertIn("without memory", r["sensitivity"])
        self.assertAlmostEqual(sum(e["rank"]["first_pct"] for e in r["entries"].values()), 100)
        self.assertEqual(len(r["correlations"]), 1)
        self.assertEqual(r["correlations"][0]["rho"], -1)

    def test_custom_comparison_reuses_seed_and_orients_bounds(self):
        rows = trials([[4, 10], [9, 8], [11, 12], [100, 101]])
        r = dict(rows=rows, analysis=analysis.analyze(rows, 121))
        a = compare(r, "a", "b", spec.WEIGHTS, seed=121)
        b = compare(r, "b", "a")
        self.assertAlmostEqual(a["delta"], -b["delta"])
        self.assertAlmostEqual(a["standard_effect"], -b["standard_effect"])
        for axis, band in a["categories"].items():
            opposite = b["categories"][axis]
            for field in ("paired_interval", "weighted_interval", "simultaneous_interval"):
                self.assertEqual(band[field], [-x for x in opposite[field][::-1]])
        self.assertEqual(a["simultaneous_interval"], [-x for x in b["simultaneous_interval"][::-1]])
        self.assertEqual(a["personalized"]["simultaneous_interval"], a["simultaneous_interval"])
        with self.assertRaises(ValueError):
            compare(r, "a", "b", {}, seed=121)
