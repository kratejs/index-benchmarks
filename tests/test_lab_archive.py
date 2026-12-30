"""Offline history, command boundaries and archive integrity, without launching apps."""

import base64
import contextlib
import io
import json
import zipfile
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import mac_study
from tools.lab import cli, history, package, report, spec
from tools.protocol import digest, loads, read
from tools.study import file_hash


class HistoricalStudy(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = history.historical_report()

    def test_known_study_and_alternative_weights(self):
        study = self.original
        self.assertEqual(study["status"], "experimental")
        self.assertEqual(study["input_pin"], digest(read(history.SOURCE)))
        self.assertEqual(len(study["rows"]), 49)
        self.assertEqual(len(study["analysis"]["pairs"]), 21)
        self.assertTrue(all(len(x["original_intervals"]) == 8 for x in study["analysis"]["pairs"]))
        c = cli.compare(study, "krate", "vite-react", history.presets()["responsive"])
        self.assertAlmostEqual(c["delta"], 7.02, places=2)
        self.assertAlmostEqual(c["contributions"]["output"], 4.97, places=2)
        self.assertEqual(c["verdict"], "ahead")
        self.assertAlmostEqual(c["personalized"]["delta"], 0.65, places=2)
        self.assertEqual(c["personalized"]["verdict"], "unresolved")
        self.assertEqual(c["simultaneous_interval"][0] < c["delta"] < c["simultaneous_interval"][1], True)

    def test_current_rescore_matches_existing_builder_and_all_intervals(self):
        with TemporaryDirectory() as temp:
            published = mac_study.build(Path(temp).resolve())
        current = history.historical_report("0.9.0")
        self.assertEqual(history.compare_published(current, published), dict(block_scores=49, intervals=168))
        broken = deepcopy(published)
        broken["pairs"][0]["low"] += 1
        with self.assertRaisesRegex(ValueError, "mismatch"):
            history.compare_published(current, broken)
        with self.assertRaisesRegex(ValueError, "wrong historical"):
            history.compare_published(self.original, published)
        with self.assertRaisesRegex(ValueError, "missing historical"):
            history.compare_published(current, dict(published, measurements=published["measurements"][1:]))

    def test_previous_curves_cannot_change_current_scoring(self):
        metrics = self.original["rows"][0]["metrics"]
        legacy = history.original_axes(metrics, "0.8.0")
        self.assertTrue(all(0 < v <= 100 for v in legacy.values()))
        altered = dict.fromkeys(metrics, 1e20)
        self.assertTrue(all(v == 0 for v in history.original_axes(altered, "0.7.0").values()))
        with self.assertRaises(ValueError):
            history.original_axes(metrics, "old")
        self.assertEqual(spec.SPEC["curve"]["curve"], "log2")

    def test_standalone_report_no_remote_assets(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "result"
            report.render(path, None, self.original)
            html = (path / "index.html").read_text()
            self.assertNotIn("<script src=", html)
            self.assertNotIn('rel="stylesheet"', html)
            self.assertIn(self.original["plan"], html)
            self.assertIn("window.indexLab", html)
            with self.assertRaises(FileExistsError):
                report.render(path, None, self.original)

    def test_modified_input_pin_is_rejected(self):
        source = read(history.SOURCE)
        source["measurements"][0]["block"] = 0
        with (
            patch.object(history, "read", return_value=source),
            self.assertRaisesRegex(ValueError, "input changed"),
        ):
            history.historical_report()


class PortableArchive(TestCase):
    def test_path_and_platform_guards(self):
        for value in [
            "",
            ".",
            "../x",
            "./x",
            "/root",
            "study/../../x",
            "C:/folder",
            "x\\file",
            "a/b ",
            "a/CON.txt",
            "a//b",
        ]:
            with self.assertRaises(ValueError, msg=value):
                package.safe_name(value)
        package.safe_name("study/implementations/next-js/app/page.jsx")
        package.safe_name("study/implementations/sveltekit/src/routes/+page.svelte")

    def test_archive_is_repeatable_and_cannot_replace_replay_source(self):
        # Use the real historical observations but compute the bootstrap only once.
        observation = history.historical_report()
        with (
            TemporaryDirectory() as temp,
            patch.object(package, "historical_report", return_value=observation),
        ):
            directory = Path(temp).resolve()
            a, b = directory / "a.zip", directory / "b.zip"
            pin = package.pack(a)
            self.assertEqual(pin, package.pack(b))
            self.assertEqual(a.read_bytes(), b.read_bytes())
            meta, decoded = package.verify_package(a, pin)
            self.assertFalse(meta["raw"])
            self.assertEqual(digest(decoded), digest(observation))
            self.assertEqual(cli.reviewed_bundle(None, observation, a, pin), pin)
            with self.assertRaisesRegex(ValueError, "wrong bundle"):
                cli.reviewed_bundle(None, dict(observation, status="verified"), a, pin)
            report.render(directory / "inline", None, observation, bundle=(a, pin))
            included = (directory / "inline/index.html").read_text()
            self.assertIn(base64.b64encode(a.read_bytes()).decode("ascii"), included)
            with patch.object(report, "INLINE_LIMIT", 0):
                report.render(directory / "sibling", None, observation, bundle=(a, pin))
            self.assertEqual(file_hash(next((directory / "sibling").glob("*.zip"))), pin)
            with self.assertRaisesRegex(ValueError, "download changed"):
                report.render(directory / "bad", None, observation, bundle=(a, "0" * 64))
            with self.assertRaises(ValueError):
                package.pack(a)
            with self.assertRaisesRegex(ValueError, "wrong ZIP"):
                package.verify_package(a, "0" * 64)
            with zipfile.ZipFile(a) as z:
                files = {n: z.read(n) for n in z.namelist()}
            self.assertFalse(any("private-runs" in name or "node_modules" in name for name in files))
            for key, content, reason in [
                ("tools/lab/analysis.py", b"print(0)", "replay source"),
                ("notes.txt", b"extra", "unexpected contents"),
                ("results.json", b"{}", "summary"),
                ("../escape", b"test", "unsafe bundle"),
            ]:
                modified = files | {key: content}
                checks = loads(modified["checksums.json"])
                checks[key] = sha256(content).hexdigest()
                modified["checksums.json"] = package.encoded(checks)
                changed = directory / "test.zip"
                with zipfile.ZipFile(changed, "w") as out:
                    for name, raw in modified.items():
                        info = zipfile.ZipInfo(name)
                        info.external_attr = 0o100644 << 16
                        out.writestr(info, raw)
                with self.assertRaisesRegex(ValueError, reason):
                    package.verify_package(changed, file_hash(changed))
            self.assertFalse((directory / "escape").exists())

    def test_redaction_scanner_blocks_local_paths(self):
        with TemporaryDirectory() as temp:
            path = Path(temp).resolve() / "evidence.json"
            path.write_text(json.dumps({"fixture": "/" + "Users/" + "example/private"}))
            with self.assertRaisesRegex(ValueError, "private content"):
                package.clean(path)


class CommandLine(TestCase):
    def test_commands_need_explicit_execution(self):
        for argv in [
            ["calibrate"],
            ["collect", "run", "--pin", "a" * 64],
            ["benchmark", "run", "--framework", "krate", "astro", "--workload", "data", "--install"],
            ["check-apps", "run", "--install"],
        ]:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                cli.main(argv)
            self.assertEqual(error.exception.code, 2)

    def test_offline_commands_never_launch_a_process(self):
        with TemporaryDirectory() as temp, patch("subprocess.Popen", side_effect=AssertionError("launched")):
            out = Path(temp) / "not-created" / "tasks.json"
            with contextlib.redirect_stderr(io.StringIO()):
                cli.main(
                    ["queue", "--devices", "mac-arm64/chromium", "--networks", "local", "--out", str(out)]
                )
                self.assertEqual(len(read(out)["jobs"]), 36)
                with self.assertRaises(SystemExit):
                    cli.main(["describe", "--out", str(out)])
            self.assertEqual(len(read(out)["jobs"]), 36)
            with contextlib.redirect_stdout(io.StringIO()) as stream:
                cli.main(["describe"])
            self.assertEqual(json.loads(stream.getvalue())["protocol"]["version"], spec.SPEC["version"])
