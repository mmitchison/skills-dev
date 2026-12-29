import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import load

reg_mod = load("notebook/scripts/agents_registry.py", "agents_registry")


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "registry.json").write_text(json.dumps({
            "user_tag": "MTM",
            "repos": ["research"],
            "wikis": [{"name": "wiki", "path": "research", "sources": "sources"}],
            "notebooks": [{"name": "notebook", "path": "research/notebook", "link_roots": ["research"]}],
        }))
        self._env = os.environ.pop("AGENTS_REGISTRY", None)
        self._cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self._cwd)
        if self._env is not None:
            os.environ["AGENTS_REGISTRY"] = self._env
        self.tmp.cleanup()

    def test_relative_paths_are_read_from_the_registry_folder(self):
        reg, path = reg_mod.load(self.root / "registry.json")
        self.assertEqual(reg["wikis"][0]["path"], str(self.root / "research"))
        self.assertEqual(reg["wikis"][0]["sources"], str(self.root / "sources"))
        self.assertEqual(reg["notebooks"][0]["path"], str(self.root / "research/notebook"))
        self.assertEqual(reg["notebooks"][0]["link_roots"], [str(self.root / "research")])
        self.assertEqual(reg["repos"], [str(self.root / "research")])

    def test_no_search_upwards(self):
        sub = self.root / "code" / "proj"
        sub.mkdir(parents=True)
        (sub / "registry.json").write_text("{}")   # planted, must not be used
        os.chdir(sub)
        self.assertEqual(reg_mod.find(), reg_mod.FALLBACK.expanduser())

    def test_environment_variable_wins(self):
        os.environ["AGENTS_REGISTRY"] = str(self.root / "elsewhere.json")
        try:
            self.assertEqual(reg_mod.find(), self.root / "elsewhere.json")
        finally:
            del os.environ["AGENTS_REGISTRY"]

    def test_missing_registry_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            reg_mod.load(self.root / "none.json")


if __name__ == "__main__":
    unittest.main()
