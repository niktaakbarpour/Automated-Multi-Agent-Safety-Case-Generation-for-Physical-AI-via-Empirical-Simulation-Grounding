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
from scripts.zenodo_flat_package import build_flat_upload, reconstruct_flat_upload, validate_flat_upload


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

    def test_final_checked_in_release_inventory_describes_all_60_dataset_files(self):
        from scripts.prepare_datasets import DEFAULT_MANIFEST, DEFAULT_PACKAGE_CONFIG
        from scripts.zenodo_flat_package import FLAT_CONFIG, _load_flat_config

        config = json.loads(DEFAULT_PACKAGE_CONFIG.read_text(encoding="utf-8"))
        flat_config = _load_flat_config(FLAT_CONFIG)
        rows = _manifest_entries(DEFAULT_MANIFEST)
        self.assertEqual(len(rows), 58)
        self.assertEqual(config["manifest_entries"], 58)
        self.assertEqual(config["checksum_entries"], 59)
        self.assertEqual(config["record_file_count"], 60)
        self.assertEqual(config["total_bytes"], 1_786_743_293)
        self.assertTrue(any(str(row["path"]).startswith("human-reference/") for row in rows))
        self.assertEqual(config["doi"], "10.5281/zenodo.24887208")
        self.assertEqual(flat_config["doi"], config["doi"])
        self.assertEqual(config["publication_status"], "published")
        self.assertEqual(flat_config["publication_status"], "published")
        self.assertEqual(config["zenodo_record_metadata"], flat_config["zenodo_record_metadata"])
        published = flat_config["zenodo_record_metadata"]
        self.assertIsNone(published["version"])
        self.assertEqual(published["title"], "Evidence-Grounded Generation and Criticism of Safety Arguments for Physical AI")
        self.assertEqual(published["access_right"], "open")
        self.assertEqual(published["license_id"], "cc-by-4.0")
        self.assertEqual([creator["name"] for creator in published["creators"]], [
            "Akbarpour, Nikta", "Hashemi, Alex", "Almohamad Alelaioy, Mhd Ryiad",
        ])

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
                download_zenodo("10.5281/zenodo.24887208", self.package, self.inventory, self.config_path)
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
            "state": "done", "submitted": True,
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


class FlatZenodoPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        (self.source / "data").mkdir(parents=True)
        (self.source / "human-reference" / "RQ4").mkdir(parents=True)
        (self.source / "scripts").mkdir()
        self.files = {
            "data/input.csv": b"id,value\n1,2\n",
            "human-reference/RQ4/approved.csv": b"decision\npass\n",
            "scripts/prepare.py": b"print('prepare')\n",
        }
        rows = []
        destinations = {}
        for name, data in self.files.items():
            path = self.source / name
            path.write_bytes(data)
            rows.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            destinations[name] = name
        self.inventory = self.root / "inventory.csv"
        with self.inventory.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["file", "bytes", "sha256"])
            writer.writeheader()
            writer.writerows({"file": r["path"], "bytes": r["bytes"], "sha256": r["sha256"]} for r in rows)
        inventory_bytes = self.inventory.read_bytes()
        (self.source / "INVENTORY.csv").write_bytes(inventory_bytes)
        sums = "".join(f"{r['sha256']}  {r['path']}\n" for r in rows)
        sums += f"{hashlib.sha256(inventory_bytes).hexdigest()}  INVENTORY.csv\n"
        (self.source / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
        self.config = self.root / "package.json"
        package = {
            "schema_version": "m6-zenodo-dataset-package/1",
            "title": "Automated Multi-Agent Safety-Case Generation for Physical AI: test",
            "version": "1.0.0", "doi": None, "publication_status": "prepared_not_published",
            "inventory": self.inventory.name, "inventory_file": "INVENTORY.csv",
            "inventory_file_sha256": hashlib.sha256(inventory_bytes).hexdigest(),
            "inventory_file_bytes": len(inventory_bytes), "checksums_file": "SHA256SUMS.txt",
            "checksums_file_sha256": hashlib.sha256((self.source/"SHA256SUMS.txt").read_bytes()).hexdigest(),
            "checksums_file_bytes": (self.source/"SHA256SUMS.txt").stat().st_size,
            "checksum_entries": 4, "manifest_entries": 3, "record_file_count": 5,
            "total_bytes": sum((self.source/name).stat().st_size for name in self.files) +
                inventory_bytes.__len__() + (self.source/"SHA256SUMS.txt").stat().st_size,
            "destinations": {**destinations, "INVENTORY.csv": "INVENTORY.csv", "SHA256SUMS.txt": "SHA256SUMS.txt"},
        }
        self.config.write_text(json.dumps(package), encoding="utf-8")
        self.upload = self.root / "upload"
        self.flat_config = self.root / "flat.json"

    def test_build_validate_and_reconstruct_round_trip(self):
        build_flat_upload(self.source, self.upload, self.config, self.inventory, self.flat_config)
        entries = validate_flat_upload(self.upload, self.flat_config)
        self.assertEqual(len(entries), 5)  # three original files plus the two original sidecars
        self.assertTrue((self.upload / "human-reference.tar.gz").is_file())
        self.assertTrue((self.upload / "scripts.tar.gz").is_file())
        reconstructed = self.root / "reconstructed"
        files = reconstruct_flat_upload(self.upload, reconstructed, self.flat_config, self.inventory, self.config)
        self.assertEqual(len(files), 5)
        self.assertEqual({p.relative_to(reconstructed).as_posix() for p in reconstructed.rglob("*") if p.is_file()},
                         set(self.files) | {"INVENTORY.csv", "SHA256SUMS.txt"})
        self.assertEqual((reconstructed / "human-reference/RQ4/approved.csv").read_bytes(),
                         self.files["human-reference/RQ4/approved.csv"])

    def test_flat_upload_rejects_corruption(self):
        build_flat_upload(self.source, self.upload, self.config, self.inventory, self.flat_config)
        with (self.upload / "input.csv").open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "size mismatch|SHA-256 mismatch"):
            validate_flat_upload(self.upload, self.flat_config)

    def test_flat_published_download_and_reconstruction(self):
        from scripts.prepare_datasets import download_zenodo

        build_flat_upload(self.source, self.upload, self.config, self.inventory, self.flat_config)
        doi = "10.5281/zenodo.123456"
        flat = json.loads(self.flat_config.read_text(encoding="utf-8"))
        record_metadata = {
            "title": "Automated Multi-Agent Safety-Case Generation for Physical AI: test",
            "version": "1.0.0", "access_right": "open", "license_id": "cc-by-4.0",
            "creators": [{"name": "Akbarpour, Nikta", "affiliation": ["York University"]}],
        }
        flat.update({"publication_status": "published", "doi": doi, "zenodo_record_metadata": record_metadata})
        self.flat_config.write_text(json.dumps(flat), encoding="utf-8")
        package = json.loads(self.config.read_text(encoding="utf-8"))
        package.update({"publication_status": "published", "doi": doi, "zenodo_record_metadata": record_metadata})
        self.config.write_text(json.dumps(package), encoding="utf-8")
        payloads = {path.name: path.read_bytes() for path in self.upload.iterdir() if path.is_file()}
        record = {
            "doi": doi,
            "metadata": {
                "version": "1.0.0",
                "title": "Automated Multi-Agent Safety-Case Generation for Physical AI: test",
                "access_right": "open", "license": {"id": "cc-by-4.0"},
                "creators": [{"name": "Akbarpour, Nikta", "affiliation": ["York University"]}],
            },
            "state": "done", "submitted": True,
            "files": [{"key": name, "size": len(data),
                       "checksum": "md5:" + hashlib.md5(data).hexdigest(),
                       "links": {"self": f"https://zenodo.org/api/files/test/{name}"}}
                      for name, data in payloads.items()],
        }

        class Response(BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                self.close()

        def open_url(url):
            if url == "https://zenodo.org/api/records/123456":
                return Response(json.dumps(record).encode())
            for name, data in payloads.items():
                if url.endswith("/" + name):
                    return Response(data)
            raise AssertionError(f"unexpected mock Zenodo URL: {url}")

        downloaded = self.root / "downloaded-upload"
        with patch("scripts.prepare_datasets._urlopen", side_effect=open_url):
            result = download_zenodo(doi, downloaded, self.inventory, self.config, self.flat_config)
        self.assertEqual(result, [])
        reconstructed = self.root / "downloaded-dataset"
        files = reconstruct_flat_upload(downloaded, reconstructed, self.flat_config, self.inventory, self.config)
        self.assertEqual(len(files), 5)
        self.assertEqual((reconstructed / "data/input.csv").read_bytes(), self.files["data/input.csv"])


if __name__ == "__main__":
    unittest.main()
