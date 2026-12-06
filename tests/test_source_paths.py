import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from source_paths import source_results_root


class SourceResultsRootTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)
        (self.project / "config").mkdir()

    def write_config(self, value):
        (self.project / "config/project.json").write_text(
            json.dumps({"source_results": value}), encoding="utf-8"
        )

    def test_environment_path_overrides_config(self):
        self.write_config("configured")
        with patch.dict(os.environ, {"M6_SOURCE_RESULTS": "env-recordings"}):
            self.assertEqual(source_results_root(self.project), (self.project / "env-recordings").resolve())

    def test_relative_config_path_resolves_from_project(self):
        self.write_config("local-recordings")
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("M6_SOURCE_RESULTS", None)
            self.assertEqual(source_results_root(self.project), (self.project / "local-recordings").resolve())

    def test_missing_input_has_actionable_error(self):
        self.write_config(None)
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("M6_SOURCE_RESULTS", None)
            with self.assertRaisesRegex(RuntimeError, "set M6_SOURCE_RESULTS"):
                source_results_root(self.project)


if __name__ == "__main__":
    unittest.main()
