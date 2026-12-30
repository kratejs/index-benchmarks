"""Check unattended job decisions, frozen collectors and the balanced CLI without real browsers."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from automation import balanced
from tools.lab.cli import parser
from tools.lab.study import design

ROOT = Path(__file__).resolve().parents[1]


class BenchmarkAutomation(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "launchd agent needs a POSIX file lock")
    def test_idle_and_daily_gate(self):
        from automation import imac
        before = dt.datetime(2030, 1, 5, 2, 16)
        due = before + dt.timedelta(minutes=1)
        with patch.object(imac, "idle", return_value=True):
            self.assertFalse(imac.scheduled(before, {}, False))
            self.assertTrue(imac.scheduled(due, {}, False))
            self.assertFalse(imac.scheduled(due, {"date": "2030-01-05"}, False))
        with patch.object(imac, "idle", return_value=False):
            self.assertFalse(imac.scheduled(due, {}, False))
            self.assertTrue(imac.scheduled(before, {}, True))

    def test_balanced_cli(self):
        cli = parser()
        for task, mode in (("content", "pilot"), ("workspace", "smoke")):
            calls = []

            def simulate(args, **options):
                cmd = cli.parse_args(list(map(str, args[3:])))
                calls.append(cmd.command)
                result = {}
                if cmd.command == "benchmark":
                    self.assertEqual(cmd.mode, mode)
                    self.assertEqual(cmd.workload, task)
                    schedule = design(cmd.ids, cmd.seed, mode)
                    self.assertEqual(schedule["size"]["blocks_per_session"] * len(cmd.ids), 98)
                    cmd.out.write_text(json.dumps({"pin": "p", "receipt": "r"}))
                elif cmd.command in ("verify", "package"):
                    self.assertEqual((cmd.pin, cmd.receipts), ("p", ["r"]))
                    result = dict(slots=98, issues=[]) if cmd.command == "verify" else dict(sha256="z")
                else:
                    self.assertEqual(cmd.pin, "z")
                return subprocess.CompletedProcess(args, 0, stdout=json.dumps(result))

            with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, "run", side_effect=simulate):
                out = Path(tmp) / "session"
                balanced.collect(task, "chromium", out)
                self.assertEqual(calls, ["benchmark", "verify", "package", "verify-package"])
                self.assertFalse(json.loads((out / "summary.json").read_text())["ranked"])

    def test_isolated_linux_collector(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "collector"
            subprocess.run([sys.executable, "-B", ROOT / "automation/prepare_linux.py", ROOT, target], check=True)
            result = subprocess.check_output([sys.executable, "-B", "index", "describe"], cwd=target)
            self.assertNotEqual(json.loads(result)["contract"],
                                "e9d35d28b184b887ccd9e57343ed6502cfa4c5efc475274f16a9b036f27a52d1")

            # Load the generated module under its own name, preserving the archive decoder.
            import hashlib
            import importlib.util
            import struct
            import zlib
            from tools.lab import visual
            from test_lab_evidence import png

            spec = importlib.util.spec_from_file_location("tools.lab.linux_visual", target / "tools/lab/visual.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            image = target / "sample.png"
            base = png(12)

            def sample(kind, data):
                block = struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
                body = base[:33] + block + base[33:]
                image.write_bytes(body)
                return image, hashlib.sha256(body).hexdigest()

            for key, payload in [(b"bKGD", b"\0\xff" * 3), (b"sBIT", b"\x08" * 3)]:
                args = sample(key, payload)
                self.assertEqual(module.load_image(*args)[0][-1], [(key, payload)])
                with self.assertRaises(ValueError):
                    visual.load_image(*args)
                with self.assertRaises(ValueError):
                    module.load_image(image, "0" * 64)

            for key, payload in [(b"bKGD", b"\xff" * 6), (b"sBIT", b"\x09" * 3), (b"tEXt", b"x")]:
                with self.assertRaises(ValueError):
                    module.load_image(*sample(key, payload))

    def test_static_digest_rejects_stale_edit(self):
        from automation import builds
        pages = builds.corpus()
        expected = builds.digest(pages)
        updated = builds.digest(builds.edit(pages))
        rows = [dict(phase=phase, pages=1000, corpus=updated if phase == "edited" else expected,
                     elapsed_ms=1, cpu_s=1, max_rss_kib=1, output_bytes=100000000)
                for phase in builds.PHASES]
        report = dict(ranked=False, builds={tool: rows for tool in builds.COMMANDS})
        builds.verify(report)
        rows[-1]["corpus"] = expected
        with self.assertRaises(ValueError):
            builds.verify(report)
