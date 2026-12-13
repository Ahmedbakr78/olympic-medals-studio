"""A run that fails (gate, manifest or crash) must leave every output file unchanged."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ITEMS = ("src", "config.yaml", "README.md", "data", "reports", "app")
CRASH = ("import src.pipeline as p\n"
         "def boom(*a, **k): raise RuntimeError('forced crash')\n"
         "p.publish_readme = boom\n"
         "p.main([])\n")


def snapshot(root: Path) -> dict[str, str]:
    """Hash of every project file except logs and Python caches."""
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.relative_to(root).parts[0] != "logs"}


class FailedRunTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "project"
        self.root.mkdir()
        for name in ITEMS:
            source = ROOT / name
            if source.is_dir():
                shutil.copytree(source, self.root / name, ignore=shutil.ignore_patterns("__pycache__", "sample"))
            else:
                shutil.copy2(source, self.root / name)

    def run_in_copy(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, *args], cwd=self.root, capture_output=True,
                              text=True, encoding="utf-8", errors="replace")

    def assert_stopped(self, result, before, *expected):
        self.assertNotEqual(result.returncode, 0, result.stderr)
        for text in expected:
            self.assertIn(text, result.stderr)
        self.assertEqual(snapshot(self.root), before)  # includes: no scratch folder left behind

    def test_validation_gate_changes_nothing(self):
        config = self.root / "config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace(
            "fuzzy_match_threshold: 75", "fuzzy_match_threshold: 95"), encoding="utf-8")
        before = snapshot(self.root)
        self.assert_stopped(self.run_in_copy("-m", "src.pipeline"), before,
                            "mapping_reviewed", "Macedonia", "Turkey")
        self.assertIn("Macedonia", (self.root / "logs" / "last_failed_validation.md").read_text(encoding="utf-8"))

    def test_changed_raw_file_changes_nothing(self):
        raw = next((self.root / "data" / "raw" / "countries").glob("countries_*.json"))
        with raw.open("ab") as fh:
            fh.write(b"x")  # also makes the JSON unreadable: the check must run before parsing
        before = snapshot(self.root)
        self.assert_stopped(self.run_in_copy("-m", "src.pipeline"), before, "manifest_hashes_match", raw.name)

    def test_crash_while_publishing_changes_nothing(self):
        (self.root / "README.md").write_text("old\n", encoding="utf-8")  # would be rewritten on success
        before = snapshot(self.root)
        self.assert_stopped(self.run_in_copy("-c", CRASH), before, "forced crash")


if __name__ == "__main__":
    unittest.main()
