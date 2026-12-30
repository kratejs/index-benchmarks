"""Check that historical Web Analysis data references reproducible, local results."""
import json
from pathlib import Path
import unittest


class Payload(unittest.TestCase):
    def test_catalogue(self):
        data = json.loads(Path("results/catalogue-metadata.json").read_text())
        self.assertTrue(data["study"]["versions"])
        for dataset in data["datasets"].values():
            for url in [dataset["archive"], *(day["file"] for day in dataset["days"])]:
                file = Path(url.split("?")[0])
                self.assertEqual(file.parent, Path("results/web"))
                self.assertTrue(file.is_file(), url)
