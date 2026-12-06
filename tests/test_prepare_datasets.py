import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.prepare_datasets import load_and_validate, prepare


class PrepareDatasetsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "package"
        self.source.mkdir()
        self.payload = b"authorized test fixture\n"
        (self.source / "recordings").mkdir()
        (self.source / "recordings" / "run.bin").write_bytes(self.payload)
        self.manifest = self.source / "M6_DATA_MANIFEST.json"
        self.write_manifest()

    def write_manifest(self, *, size=None, checksum=None, path="recordings/run.bin"):
        self.manifest.write_text(json.dumps({"files": [{
            "path": path,
            "destination": "rq1/input/run.bin",
            "size_bytes": len(self.payload) if size is None else size,
            "sha256": hashlib.sha256(self.payload).hexdigest() if checksum is None else checksum,
        }]}))

    def test_validate_and_symlink_mapping(self):
        files = load_and_validate(self.source, self.manifest)
        output = self.root / "prepared"
        prepare(files, output, "symlink")
        mapped = output / "rq1/input/run.bin"
        self.assertTrue(mapped.is_symlink())
        self.assertEqual(mapped.read_bytes(), self.payload)

    def test_copy_mapping(self):
        files = load_and_validate(self.source, self.manifest)
        output = self.root / "prepared"
        prepare(files, output, "copy")
        mapped = output / "rq1/input/run.bin"
        self.assertFalse(mapped.is_symlink())
        self.assertEqual(mapped.read_bytes(), self.payload)

    def test_missing_file_rejected(self):
        self.write_manifest(path="missing.bin")
        with self.assertRaisesRegex(ValueError, "missing file"):
            load_and_validate(self.source, self.manifest)

    def test_incorrect_size_rejected(self):
        self.write_manifest(size=len(self.payload) + 1)
        with self.assertRaisesRegex(ValueError, "size mismatch"):
            load_and_validate(self.source, self.manifest)

    def test_incorrect_hash_rejected(self):
        self.write_manifest(checksum="0" * 64)
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            load_and_validate(self.source, self.manifest)

    def test_traversal_rejected(self):
        self.write_manifest(path="../outside.bin")
        with self.assertRaisesRegex(ValueError, "stay within its root"):
            load_and_validate(self.source, self.manifest)

    def test_destination_traversal_rejected(self):
        self.manifest.write_text(json.dumps({"files": [{
            "path": "recordings/run.bin",
            "destination": "../outside.bin",
            "size_bytes": len(self.payload),
            "sha256": hashlib.sha256(self.payload).hexdigest(),
        }]}))
        with self.assertRaisesRegex(ValueError, "destination.*stay within its root"):
            load_and_validate(self.source, self.manifest)

    def test_existing_destination_not_overwritten(self):
        files = load_and_validate(self.source, self.manifest)
        output = self.root / "prepared"
        target = output / "rq1/input/run.bin"
        target.parent.mkdir(parents=True)
        target.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
            prepare(files, output, "symlink")
        self.assertEqual(target.read_bytes(), b"keep")

    def test_symlinked_destination_parent_cannot_escape(self):
        files = load_and_validate(self.source, self.manifest)
        output = self.root / "prepared"
        output.mkdir()
        external = self.root / "external"
        external.mkdir()
        (output / "rq1").symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "destination escapes preparation root"):
            prepare(files, output, "symlink")


if __name__ == "__main__":
    unittest.main()
