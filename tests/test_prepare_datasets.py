import hashlib
import json
import csv
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from scripts.prepare_datasets import (
    _manifest_entries,
    download_zenodo,
    load_and_validate,
    prepare,
    validate_public_package,
)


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


class ZenodoManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / "dataset"
        self.package.mkdir()
        self.payload = b"public numeric dataset fixture\n"
        self.payload_name = "data/numeric.bin"
        (self.package / "data").mkdir()
        (self.package / self.payload_name).write_bytes(self.payload)
        self.inventory = self.root / "inventory.csv"
        self.write_inventory()
        self.inventory_file = (self.package / "INVENTORY.csv")
        self.inventory_file.write_bytes(self.inventory.read_bytes())
        self.checksums = self.package / "SHA256SUMS.txt"
        self.write_checksums()
        self.config_path = self.root / "package.json"
        self.write_config()

    def write_inventory(self, *, payload_hash=None, payload_size=None):
        digest = payload_hash or hashlib.sha256(self.payload).hexdigest()
        size = len(self.payload) if payload_size is None else payload_size
        with self.inventory.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["file", "bytes", "sha256", "purpose", "rights"])
            writer.writeheader()
            writer.writerow({
                "file": self.payload_name,
                "bytes": size,
                "sha256": digest,
                "purpose": "test fixture",
                "rights": "test-only",
            })

    def write_checksums(self):
        self.checksums.write_text(
            f"{hashlib.sha256(self.payload).hexdigest()}  {self.payload_name}\n"
            f"{hashlib.sha256(self.inventory.read_bytes()).hexdigest()}  INVENTORY.csv\n",
            encoding="utf-8",
        )

    def write_config(self, *, status="prepared_not_published", doi=None):
        files = [self.package / self.payload_name, self.inventory_file, self.checksums]
        config = {
            "schema_version": "m6-zenodo-dataset-package/1",
            "title": "Automated Multi-Agent Safety-Case Generation for Physical AI: test",
            "version": "1.0.0",
            "doi": doi,
            "publication_status": status,
            "inventory": self.inventory.name,
            "inventory_file": "INVENTORY.csv",
            "inventory_file_sha256": hashlib.sha256(self.inventory_file.read_bytes()).hexdigest(),
            "inventory_file_bytes": self.inventory_file.stat().st_size,
            "checksums_file": "SHA256SUMS.txt",
            "checksums_file_sha256": hashlib.sha256(self.checksums.read_bytes()).hexdigest(),
            "checksums_file_bytes": self.checksums.stat().st_size,
            "checksum_entries": 2,
            "manifest_entries": 1,
            "record_file_count": 3,
            "total_bytes": sum(path.stat().st_size for path in files),
            "destinations": {
                self.payload_name: "rq2/numeric.bin",
                "INVENTORY.csv": "metadata/INVENTORY.csv",
                "SHA256SUMS.txt": "metadata/SHA256SUMS.txt",
            },
        }
        self.config_path.write_text(json.dumps(config), encoding="utf-8")

    def test_csv_inventory_and_destination_mapping(self):
        files = load_and_validate(
            self.package,
            self.inventory,
            {self.payload_name: "rq2/numeric.bin"},
        )
        self.assertEqual(files, [((self.package / self.payload_name).resolve(), Path("rq2/numeric.bin"))])

    def test_public_package_validates_all_checksum_layers(self):
        files = validate_public_package(self.package, self.inventory, self.config_path)
        self.assertEqual(len(files), 3)
        self.assertEqual({destination.as_posix() for _, destination in files}, {
            "rq2/numeric.bin", "metadata/INVENTORY.csv", "metadata/SHA256SUMS.txt",
        })

    def test_final_checked_in_release_inventory_has_all_60_upload_files(self):
        from scripts.prepare_datasets import DEFAULT_MANIFEST, DEFAULT_PACKAGE_CONFIG

        config = json.loads(DEFAULT_PACKAGE_CONFIG.read_text(encoding="utf-8"))
        rows = _manifest_entries(DEFAULT_MANIFEST)
        self.assertEqual(len(rows), 58)
        self.assertEqual(config["manifest_entries"], 58)
        self.assertEqual(config["checksum_entries"], 59)
        self.assertEqual(config["record_file_count"], 60)
        self.assertEqual(config["total_bytes"], 1_786_743_293)
        self.assertTrue(any(str(row["path"]).startswith("human-reference/") for row in rows))
        self.assertEqual(config["doi"], None)
        self.assertEqual(config["publication_status"], "prepared_not_published")

    def test_public_package_rejects_inventory_size_mismatch(self):
        self.write_inventory(payload_size=len(self.payload) + 1)
        self.inventory_file.write_bytes(self.inventory.read_bytes())
        self.write_checksums()
        self.write_config()
        with self.assertRaisesRegex(ValueError, "size mismatch"):
            validate_public_package(self.package, self.inventory, self.config_path)

    def test_public_package_rejects_mismatched_sidecar_checksum(self):
        self.checksums.write_text("0" * 64 + f"  {self.payload_name}\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SHA256SUMS.txt is missing or does not match"):
            validate_public_package(self.package, self.inventory, self.config_path)

    def test_reserved_doi_is_refused_before_network_access(self):
        with patch("scripts.prepare_datasets._urlopen") as open_url:
            with self.assertRaisesRegex(ValueError, "not marked published"):
                download_zenodo("10.5281/zenodo.123456", self.package, self.inventory, self.config_path)
        open_url.assert_not_called()

    def test_published_record_download_checks_files_then_validates(self):
        doi = "10.5281/zenodo.123456"
        self.write_config(status="published", doi=doi)
        package_files = {
            self.payload_name: self.payload,
            "INVENTORY.csv": self.inventory.read_bytes(),
            "SHA256SUMS.txt": self.checksums.read_bytes(),
        }
        record = {
            "doi": doi,
            "metadata": {
                "version": "1.0.0",
                "title": "Automated Multi-Agent Safety-Case Generation for Physical AI: test",
            },
            "files": [
                {
                    "key": name,
                    "size": len(content),
                    "links": {"self": f"https://zenodo.org/api/files/test/{name}"},
                }
                for name, content in package_files.items()
            ],
        }

        class Response(BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                self.close()

        def open_url(url):
            if isinstance(url, str) and url == "https://zenodo.org/api/records/123456":
                return Response(json.dumps(record).encode("utf-8"))
            for name, content in package_files.items():
                if isinstance(url, str) and url.endswith("/" + name):
                    return Response(content)
            raise AssertionError(f"unexpected test URL: {url}")

        # Download into a fresh data directory; keep the fixture inventory outside it.
        target = self.root / "downloaded"
        with patch("scripts.prepare_datasets._urlopen", side_effect=open_url):
            validated = download_zenodo(doi, target, self.inventory, self.config_path)
        self.assertEqual(len(validated), 3)
        self.assertEqual((target / self.payload_name).read_bytes(), self.payload)
        self.assertTrue((target / "INVENTORY.csv").is_file())
        self.assertTrue((target / "SHA256SUMS.txt").is_file())


if __name__ == "__main__":
    unittest.main()
