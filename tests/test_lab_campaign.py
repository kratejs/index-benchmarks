"""Synthetic campaign inputs for coverage, regressions and independent review policy."""

from copy import deepcopy
from unittest import TestCase

from tools.lab import analysis, campaign, governance, spec, validation
from tools.protocol import digest

IDS = ["krate", "vite-react"]
LINK = "https://github.com/lksslbh/index/issues/"


def queue(**options):
    defaults = dict(
        tracks=["standard"],
        workloads=list(spec.WORKLOADS),
        scales=["small"],
        networks=["local"],
        devices=["mac-arm64/chromium"],
    )
    return campaign.release_queue(IDS, **(defaults | options))


def cell(q, key, seed=3, day=1, shift=0):
    job = q["jobs"][key]
    machine = dict(
        system="Darwin",
        cpu="Test processor",
        cores=4,
        ram_mib=8192,
        os="Test",
        architecture="arm64",
        device=job["device"],
        engine=job["engine"],
        browser="Test",
        graphics={"renderer": "test"},
        viewport=[1366, 768, 1],
        presentation="headless",
        node="test",
        npm="test",
        python="test",
    )
    plan = dict(
        version=q["version"],
        created="2022-12-31T18:00:00Z",
        pilot=dict(pin=digest(["pilot", seed]), receipt=digest(["pilot receipt", seed])),
        contract=q["contract"],
        method=q["method"],
        mode="study",
        config=job["config"],
        engine=job["engine"],
        ids=job["ids"],
        machine=machine,
        limits={},
        queue=[digest(q), key],
        adapter="local",
        instrument="local",
        tuning=spec.SPEC["tracks"][job["config"]["track"]],
        seed=seed,
        challenge=seed + 1,
        conflict={"krate": ["lksslbh"]},
        schedule=dict(size=dict(blocks_per_session=6)),
        builds={k: dict(v, source=digest(k)) for k, v in q["releases"].items()},
    )
    pin = digest(plan)
    rows = []
    for session in (1, 2, 3):
        for block in range(1, 7):
            for tool in job["ids"]:
                value = (101 + shift if tool == "krate" else 99) + session / 100
                rows.append(
                    dict(
                        session=session,
                        block=block,
                        tool=tool,
                        failed=[],
                        axes=dict.fromkeys(spec.WEIGHTS, value),
                        metrics=dict(test_cost=180 - value),
                    )
                )
    minute = list(q["jobs"]).index(key)
    report = dict(
        windows=[
            dict(
                start=f"2023-01-{day + i:02d}T00:{minute:02d}:00+00:00",
                stop=f"2023-01-{day + i:02d}T00:{minute:02d}:30+00:00",
            )
            for i in range(3)
        ],
        rows=rows,
        plan=pin,
        mode="study",
        analysis=analysis.analyze(rows, seed, draws=1000),
        issues=[],
        receipts=[digest([pin, n]) for n in range(3)],
        finished=f"2023-01-{day:02d}T15:00:00+00:00",
    )
    return plan, report


def pilots():
    q = queue(workloads=["dashboard"])
    items = []
    for n in (1, 3):
        plan, report = cell(q, next(iter(q["jobs"])), seed=n, day=n)
        plan["ids"] = IDS + ["astro"]
        plan["mode"] = report["mode"] = "pilot"
        report["windows"] = report["windows"][:1]
        report["receipts"] = report["receipts"][:1]
        report["rows"] = [
            dict(
                session=1,
                block=j,
                tool=tool,
                failed=[],
                metrics=dict(response=i * n, transfer=i * 5 + 1, memory=(10 - i) * 3),
                axes=dict.fromkeys(spec.WEIGHTS, i * 20),
            )
            for j in range(6)
            for i, tool in enumerate(plan["ids"])
        ]
        report["plan"] = digest(plan)
        items.append((plan, report))
    return items


class Campaign(TestCase):
    def test_device_matrix_has_no_emulated_native_cells(self):
        devices = [k + "/" + engine for k, engines in spec.SPEC["devices"].items() for engine in engines]
        q = queue(
            tracks=["standard", "optimized"],
            scales=spec.SPEC["scales"],
            networks=list(spec.SPEC["network"]),
            devices=devices,
        )
        self.assertEqual(len(q["jobs"]), 6 * 3 * 4 * 2 * len(devices))
        self.assertEqual(q["jobs"]["standard.data.small.local.mac-arm64.chromium"]["adapter"], "local")
        for job in q["jobs"].values():
            if job["engine"] == "safari" or job["device"].startswith(("ios", "android")):
                self.assertEqual(job["adapter"], "external")
        self.assertEqual(q["changed"], list(q["releases"]))
        newer = queue(previous=q)
        self.assertEqual(newer["changed"], [])
        self.assertEqual(newer["prior"], digest(q))
        q["releases"]["krate"]["version"] = "test-previous"
        self.assertEqual(queue(previous=q)["changed"], ["krate"])
        for bad in (
            dict(workloads=[]),
            dict(devices=["ios-current/chromium"]),
            dict(scales=["small", "small"]),
        ):
            with self.assertRaises(ValueError):
                queue(**bad)

    def test_workload_os_device_and_browser_shares(self):
        q = queue(
            devices=["mac-arm64/chromium", "mac-arm64/firefox", "linux-arm64/webkit", "linux-x64/chromium"]
        )
        weights = campaign.shares(q["jobs"])
        self.assertAlmostEqual(sum(weights.values()), 1)
        for name, w in spec.WORKLOADS.items():
            selected = {k: v for k, v in weights.items() if k.startswith("standard." + name + ".")}
            self.assertAlmostEqual(sum(selected.values()), w["weight"] / 100)
            self.assertAlmostEqual(sum(v for k, v in selected.items() if "mac-arm64" in k), w["weight"] / 200)
            self.assertAlmostEqual(
                sum(v for k, v in selected.items() if "linux-arm64" in k), w["weight"] / 400
            )

    def test_missing_material_never_reweights_a_campaign(self):
        q = queue(workloads=["commerce"])
        key = next(iter(q["jobs"]))
        returned = {key: cell(q, key)}
        incomplete = campaign.combine(q, returned, "standard")
        self.assertEqual(incomplete["entries"], {})
        self.assertIn("dynamic", incomplete["missing_tasks"])
        result = campaign.combine(q, returned, "standard", "commerce")
        self.assertEqual(set(result["entries"]), set(IDS))
        self.assertEqual(result["valid_cells"], 1)
        self.assertEqual(result["coverage_pct"], 100)
        self.assertEqual(result["status"], "experimental")
        for key_to_change, value in [("machine", {}), ("contract", "b" * 64), ("queue", [])]:
            bad = deepcopy(returned)
            bad[key][0][key_to_change] = value
            with self.assertRaises(ValueError):
                campaign.combine(q, bad, "standard", "commerce")

    def test_six_workloads_separate_tracks_and_paired_inference(self):
        q = queue(tracks=["standard", "optimized"])
        standard = {
            k: cell(q, k, shift=10 if ".commerce." in k else 0) for k in q["jobs"] if k.startswith("standard")
        }
        result = campaign.combine(q, standard, "standard")
        self.assertAlmostEqual(result["pairs"][0]["delta"], 4)
        self.assertAlmostEqual(sum(result["pairs"][0]["contributions"].values()), 4)
        self.assertEqual(result["pairs"][0]["verdict"], "ahead")
        self.assertEqual(result["entries"]["krate"]["rank"]["best"], 1)
        self.assertFalse(campaign.combine(q, standard, "optimized")["entries"])
        first = next(iter(standard))
        del standard[first]
        incomplete = campaign.combine(q, standard, "standard")
        self.assertFalse(incomplete["entries"])
        self.assertEqual(incomplete["missing"], [first])
        self.assertLess(incomplete["coverage_pct"], 100)

    def test_device_day_grouping_keeps_shared_noise_and_rejects_parallel_cells(self):
        q = queue(workloads=["dashboard"], networks=["local", "mobile"])
        returned = {k: cell(q, k) for k in q["jobs"]}
        first, second = list(returned)
        for key, (_, report) in returned.items():
            for row in report["rows"]:
                if row["tool"] == "krate":
                    sign = 1 if key == first else -1
                    row["axes"] = dict.fromkeys(spec.WEIGHTS, 100 + sign * 30 * (row["session"] - 2))
            report["analysis"] = analysis.analyze(report["rows"], 1, draws=1000)
        result = campaign.combine(q, returned, "standard", "dashboard")
        self.assertEqual(result["clusters"], {"mac-arm64": 3})
        # The opposite 30-point shocks cancel. Only the common 0.01 step in the second entrant remains.
        self.assertAlmostEqual(result["pairs"][0]["standard_error"], 0.01 / (3**0.5), places=10)
        returned[second][1]["windows"] = returned[first][1]["windows"]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            campaign.combine(q, returned, "standard", "dashboard")

    def test_small_samples_in_campaign_and_release_alerts(self):
        q = queue(workloads=["dashboard"])
        key = next(iter(q["jobs"]))
        before, after = cell(q, key), cell(q, key, seed=8, day=7)
        for row in before[1]["rows"]:
            value = 100 + (row["session"] + 2 if row["tool"] == "krate" else 0)
            row["axes"] = dict.fromkeys(spec.WEIGHTS, value)
        before[1]["analysis"] = analysis.analyze(before[1]["rows"], 1, draws=1000)
        result = campaign.combine(q, {key: before}, "standard", "dashboard")
        pair = result["pairs"][0]
        self.assertEqual(pair["verdict"], "unresolved")
        self.assertAlmostEqual(pair["standard_error"], 1 / (3**0.5))
        self.assertAlmostEqual(pair["low"], before[1]["analysis"]["pairs"][0]["low"])
        for row in after[1]["rows"]:
            row["axes"] = dict.fromkeys(spec.WEIGHTS, 100)
        after[1]["analysis"] = analysis.analyze(after[1]["rows"], 8, draws=1000)
        after[0]["builds"]["krate"]["version"] = "other"
        after[1]["plan"] = digest(after[0])
        series = next(s for s in campaign.history([before, after]) if s["tool"] == "krate")
        change = series["releases"][1]["change"]
        self.assertLess(change["points"] + change["bootstrap_radius"], -2)
        self.assertFalse(change["alert"])
        self.assertEqual(change["interpretation"], "unresolved")
        self.assertFalse(change["adjusted"]["alert"])

    def test_schedule_omission_cannot_make_a_smaller_complete_campaign(self):
        q = queue(tracks=["standard", "optimized"], networks=["local", "mobile"])
        for change in ("omit", "exclude", "policy", "aggregation", "pin", "adapter"):
            altered = deepcopy(q)
            key = next(iter(altered["jobs"]))
            if change == "omit":
                del altered["jobs"][key]
            elif change == "exclude":
                altered["jobs"][key]["ids"].pop()
            elif change == "adapter":
                altered["jobs"][key]["adapter"] = "external"
            elif change == "pin":
                altered["releases"]["krate"]["version"] = "another"
            else:
                altered[change] = "new"
            with self.assertRaisesRegex(ValueError, "registered design"):
                campaign.combine(altered, {}, "standard")
        # The selection itself may be narrow, but all cells of it must exist.
        campaign.validate_queue(queue(previous=q, networks=["mobile"]))

    def test_one_occupied_device_cannot_fill_two_tracks_at_once(self):
        q = queue(tracks=["standard", "optimized"], workloads=["data", "dashboard"])
        standard, _, optimized, _ = q["jobs"]
        a, b = cell(q, standard), cell(q, optimized)
        b[1]["windows"] = a[1]["windows"]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            campaign.combine(q, {standard: a, optimized: b}, "standard", "data")

    def test_only_complete_designs_expose_condition_reversals(self):
        q = queue(workloads=["commerce"], scales=["small", "large"], networks=["local", "mobile"])
        samples = {k: cell(q, k, shift=-6 if ".large." in k else 12) for k in q["jobs"]}
        overall, commerce = campaign.all_views(q, samples, "standard", None)
        self.assertNotIn("components", overall)
        self.assertEqual(set(commerce["evidence"]), samples.keys())
        slices = commerce["components"]
        for dim in ("scale", "network"):
            rows = [r for r in slices if r["dimension"] == dim]
            self.assertAlmostEqual(sum(r["share"] for r in rows), 1)
            for tool in IDS:
                self.assertAlmostEqual(
                    sum(r["scores"][tool] * r["share"] for r in rows), commerce["entries"][tool]["index"]
                )
        sizes = {r["level"]: r["scores"] for r in slices if r["dimension"] == "scale"}
        self.assertGreater(sizes["small"]["krate"], sizes["small"]["vite-react"])
        self.assertLess(sizes["large"]["krate"], sizes["large"]["vite-react"])

    def test_independent_pilots_expose_repeated_metric_overlap(self):
        items = pilots()
        self.assertEqual(len(validation.pilot_matrix(items)["category_pairs"]), 28)
        self.assertEqual(len(validation.pilot_matrix(items)["pairs"]), 3)
        self.assertTrue(all(p["inspect"] for p in validation.pilot_matrix(items)["pairs"]))
        self.assertFalse(validation.pilot_matrix(items)["ranked"])
        with self.assertRaises(ValueError):
            validation.pilot_matrix([items[0], items[0]])
        items[1][1]["windows"] = items[0][1]["windows"]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            validation.pilot_matrix(items)

    def test_history_separates_repeat_drift_and_trends_relative_to_unchanged_tools(self):
        q = queue(workloads=["data"])
        key = next(iter(q["jobs"]))
        before = cell(q, key)
        after = cell(q, key, seed=8, day=7)
        for r in after[1]["rows"]:
            r["axes"] = {a: x - 9 for a, x in r["axes"].items()}
        after[1]["analysis"] = analysis.analyze(after[1]["rows"], 8, draws=1000)
        for entry in campaign.history([before, after]):
            measurement = entry["releases"][1]["change"]
            self.assertEqual(measurement["interpretation"], "repeat drift")
            self.assertFalse(measurement["alert"])
            self.assertAlmostEqual(measurement["adjusted"]["points"], 0)
        after[0]["builds"]["krate"]["version"] = "other"
        after[1]["plan"] = digest(after[0])
        changed = next(s for s in campaign.history([before, after]) if s["tool"] == "krate")["releases"][1][
            "change"
        ]
        self.assertTrue(changed["alert"])
        self.assertFalse(changed["adjusted"]["alert"])
        self.assertEqual(changed["adjusted"]["interpretation"], "practical tie")
        after[1]["windows"] = before[1]["windows"]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            campaign.history([before, after])

    def test_history_splits_methods_and_hardware(self):
        q = queue(workloads=["commerce"])
        key = next(iter(q["jobs"]))
        old = cell(q, key)
        q["releases"]["krate"]["version"] = "new"
        q["releases"]["krate"]["lock"] = digest("change")
        q["contract"] = digest("new")
        new = cell(q, key, seed=7, day=6, shift=-6)
        changed = next(r for r in campaign.history([new, old]) if r["tool"] == "krate")
        self.assertTrue(changed["releases"][-1]["change"]["alert"])
        adjusted = changed["releases"][-1]["change"]["adjusted"]
        self.assertEqual(adjusted["controls"], ["vite-react"])
        self.assertAlmostEqual(adjusted["points"], -6)
        self.assertTrue(adjusted["alert"])
        self.assertAlmostEqual(changed["releases"][-1]["change"]["raw"]["test_cost"], 6)
        self.assertEqual(changed["releases"][-1]["change"]["interpretation"], "regression")
        with self.assertRaises(ValueError):
            campaign.history([old, old])
        for key in ["method", "machine", "config", "instrument"]:
            varied = deepcopy(new)
            varied[0][key] = (
                (varied[0][key] | {"extra": "different"}) if key in ("config", "machine") else str(key)
            )
            varied[1]["plan"] = digest(varied[0])
            self.assertTrue(all(len(g["releases"]) == 1 for g in campaign.history([old, varied])))


class Review(TestCase):
    @classmethod
    def setUpClass(cls):
        q = queue(workloads=["dashboard"])
        key = next(iter(q["jobs"]))
        cls.plan, cls.report = cell(q, key)
        cls.package = digest("test-package")
        cls.replica = (*cell(q, key, seed=21, day=3), digest("test-package-2"))

    def ledger(self):
        ledger = governance.template(self.plan, self.report, self.package)
        ledger.update(
            operator="test-runner",
            maintainers={"krate": ["lksslbh"], "vite-react": ["test-maintainer"]},
            package_url=LINK + "50",
        )
        ledger["registration"].update(at="2022-12-31T19:00:00Z", url=LINK + "51")
        for entry in ledger["implementations"].values():
            entry.update(changes="standard", url=LINK + "52")
        return ledger

    def add(self, ledger, who):
        history = ledger["decisions"]
        history.append(
            dict(
                author=who,
                target=governance.decision_target(ledger),
                evidence=LINK + str(60 + len(history)),
                date="2024-05-06",
                checks=dict.fromkeys(governance.GATES, True),
                decision="approve",
                summary=ledger["summary"],
                previous=digest(history[-1]) if history else None,
            )
        )

    def status(self, ledger, replica=None):
        return governance.assess(self.plan, self.report, self.package, ledger, replica)

    def test_evidence_and_independence_at_each_level(self):
        self.assertEqual(self.status(None), "experimental")
        ledger = self.ledger()
        self.assertEqual(self.status(ledger), "reproducible")
        self.add(ledger, "test-a")
        self.assertEqual(self.status(ledger), "reviewed")
        ledger["replication"] = dict(
            operator="test-third-party",
            summary=digest(self.replica[1]),
            package=self.replica[2],
            url=LINK + "80",
        )
        with self.assertRaises(ValueError):
            self.status(ledger)
        self.assertEqual(self.status(ledger, self.replica), "replicated")
        self.add(ledger, "test-b")
        self.assertEqual(self.status(ledger, self.replica), "verified")
        ledger["decisions"][0]["evidence"] = LINK + "456"
        with self.assertRaisesRegex(ValueError, "history"):
            self.status(ledger, self.replica)

    def test_no_self_review_or_undisclosed_conflict(self):
        for who in ("LKSSLbh", "test-runner", "TEST-maintainer"):
            ledger = self.ledger()
            self.add(ledger, who)
            with self.assertRaisesRegex(ValueError, "independent"):
                self.status(ledger)
        ledger = self.ledger()
        ledger["maintainers"]["krate"] = ["someone-else"]
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.status(ledger)
        ledger = self.ledger()
        self.add(ledger, "test-a")
        ledger["decisions"][0]["checks"]["budget"] = False
        with self.assertRaisesRegex(ValueError, "findings"):
            self.status(ledger)
        ledger = self.ledger()
        ledger["receipts"] = []
        with self.assertRaisesRegex(ValueError, "target"):
            self.status(ledger)

    def test_registration_and_budget_precede_independent_approvals(self):
        ledger = self.ledger()
        draft = governance.pending(ledger, "test-a")
        self.assertEqual(draft["decision"], "pending")
        self.assertFalse(any(draft["checks"].values()))
        self.assertIsNone(draft["previous"])
        self.add(ledger, "test-a")
        for reason, modify in (
            ("registration", lambda record: record["registration"].update(at="2023-01-03T12:00:00Z")),
            ("budget", lambda record: record["implementations"]["krate"].update(minutes=1)),
            ("budget", lambda record: record["implementations"]["vite-react"].update(source="0" * 64)),
            (
                "attempt",
                lambda record: record["attempts"].append(
                    dict(plan=record["plan"], url=LINK + "54", reason="invalid")
                ),
            ),
            ("history", lambda record: record.update(operator="different-operator")),
        ):
            bad = deepcopy(ledger)
            modify(bad)
            with self.assertRaisesRegex(ValueError, reason):
                self.status(bad)
        self.add(ledger, "test-b")
        ledger["decisions"][-1]["date"] = "2024-05-05"
        with self.assertRaisesRegex(ValueError, "date"):
            self.status(ledger)
        changed = deepcopy(self.replica[:2])
        changed[0]["pilot"] = self.plan["pilot"]
        changed[1]["plan"] = digest(changed[0])
        with self.assertRaisesRegex(ValueError, "pilot"):
            governance.check_replication(self.plan, self.report, changed)

    def test_reused_or_inconsistent_replication_fails(self):
        with self.assertRaisesRegex(ValueError, "independent"):
            governance.check_replication(self.plan, self.report, (self.plan, self.report))
        q = queue(workloads=["dashboard"])
        different = cell(q, next(iter(q["jobs"])), seed=19, day=3, shift=12)
        with self.assertRaisesRegex(ValueError, "unresolved"):
            governance.check_replication(self.plan, self.report, different)
