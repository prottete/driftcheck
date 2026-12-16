import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import driftcheck as dc


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "data"
        self.root.mkdir()
        self.baseline = self.root.parent / "baseline.json"
        (self.root / "one").write_bytes(b"test")

    def invoke(self, mode, path=None):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(io.StringIO()):
            code = dc.main([mode, str(self.root), str(path or self.baseline), "--json"])
        return code, json.loads(output.getvalue()) if code != 2 else None

    def test_clean_then_same_size_edit(self):
        self.assertEqual(self.invoke("snapshot"), (0, {"files": 1}))
        self.assertEqual(self.invoke("check")[0], 0)
        (self.root / "one").write_bytes(b"best")
        code, diff = self.invoke("check")
        self.assertEqual((code, diff["changed"]), (1, ["one"]))

    def test_rename(self):
        self.invoke("snapshot")
        (self.root / "one").rename(self.root / "two")
        self.assertEqual(self.invoke("check")[1]["possible_moves"], [{"from": "one", "to": "two"}])

    def test_duplicate_digests_are_ambiguous(self):
        result = dc.compare({"a": "x", "b": "x"}, {"c": "x"})
        self.assertEqual(result["possible_moves"], [])
        self.assertEqual(result["removed"], ["a", "b"])
        self.assertEqual(result["added"], ["c"])

    def test_refuse_overwrite(self):
        self.invoke("snapshot")
        self.assertEqual(self.invoke("snapshot")[0], 2)

    def test_keep_snapshot_outside(self):
        self.assertEqual(self.invoke("snapshot", self.root / "data.json")[0], 2)

    def test_malformed_data(self):
        for text in ["[]", "{", '{"files": {}, "files": {}}',
                     json.dumps({"format": dc.FORMAT, "files": {"bad": "123"}})]:
            self.baseline.write_text(text)
            self.assertEqual(self.invoke("check")[0], 2)

    def test_links_are_skipped(self):
        try:
            (self.root / "self").symlink_to(self.root, target_is_directory=True)
            (self.root / "alias").symlink_to(self.root / "one")
        except OSError:
            self.skipTest("Symlink creation unavailable")
        self.assertEqual(list(dc.inventory(self.root)), ["one"])

    def test_hidden_and_nested_files(self):
        (self.root / "sub").mkdir()
        (self.root / "sub" / ".config").touch()
        self.assertIn("sub/.config", dc.inventory(self.root))
