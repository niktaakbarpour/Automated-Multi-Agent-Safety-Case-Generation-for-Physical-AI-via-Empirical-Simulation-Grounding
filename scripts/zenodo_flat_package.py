"""Build, validate, and reconstruct the flat M6 Zenodo upload layout."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import tarfile
from pathlib import Path, PurePosixPath

from scripts.prepare_datasets import (
    DEFAULT_MANIFEST,
    DEFAULT_PACKAGE_CONFIG,
    _manifest_entries,
    _normalize_doi,
    load_and_validate,
    _read_package_config,
    _read_sha256sums,
    _relative_path,
    _sha256,
    validate_public_package,
)

UPLOAD_INVENTORY = "UPLOAD-INVENTORY.csv"
UPLOAD_CHECKSUMS = "UPLOAD-SHA256SUMS.txt"
FLAT_CONFIG = Path(__file__).resolve().parents[1] / "data_manifests/zenodo-v1-flat-upload-package.json"


def _safe_tar_members(archive: tarfile.TarFile) -> list[tarfile.TarInfo]:
    members = archive.getmembers()
    names: set[str] = set()
    for member in members:
        path = PurePosixPath(member.name)
        if path.is_absolute() or ".." in path.parts or not path.parts:
            raise ValueError(f"unsafe path in flat upload archive: {member.name}")
        if not (member.isfile() or member.isdir()):
            raise ValueError(f"unsupported non-file entry in flat upload archive: {member.name}")
        if member.name in names:
            raise ValueError(f"duplicate archive member: {member.name}")
        names.add(member.name)
    return members


def _load_flat_config(path: Path) -> dict:
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read flat upload configuration {path}: {exc}") from exc
    if config.get("schema_version") != "m6-zenodo-flat-upload/1":
        raise ValueError("unsupported flat Zenodo upload configuration")
    if config.get("publication_status") not in {"prepared_not_published", "published"}:
        raise ValueError("unsupported flat upload publication status")
    doi = config.get("doi")
    if doi is not None:
        if not isinstance(doi, str):
            raise ValueError("flat upload DOI must be a string or null")
        _normalize_doi(doi)
    if config.get("publication_status") == "published" and not doi:
        raise ValueError("published flat upload configuration requires the verified DOI")
    if not isinstance(config.get("files"), list):
        raise ValueError("flat upload configuration has no file list")
    return config


def validate_flat_upload(upload_root: Path, flat_config_path: Path = FLAT_CONFIG) -> list[dict]:
    """Validate upload-level hashes, original manifests, tar membership and path map."""
    config = _load_flat_config(flat_config_path)
    root = upload_root.resolve(strict=True)
    files = config["files"]
    expected = {entry["upload_path"]: entry for entry in files}
    expected.update({UPLOAD_INVENTORY: config["upload_inventory"], UPLOAD_CHECKSUMS: config["upload_checksums"]})
    actual = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"flat upload must not contain symlinks: {path.relative_to(root)}")
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
    if actual != set(expected):
        raise ValueError(f"flat upload file set mismatch; missing={sorted(set(expected)-actual)}; extra={sorted(actual-set(expected))}")
    for name, entry in expected.items():
        path = root / name
        size, digest = entry["size_bytes"], entry["sha256"]
        if path.stat().st_size != size:
            raise ValueError(f"flat upload size mismatch: {name}")
        if _sha256(path) != digest:
            raise ValueError(f"flat upload SHA-256 mismatch: {name}")
    supplied = _read_sha256sums(root / UPLOAD_CHECKSUMS)
    checksum_targets = set(expected) - {UPLOAD_CHECKSUMS}
    if set(supplied) != checksum_targets:
        raise ValueError("upload checksum manifest does not cover every upload file except itself")
    for name in checksum_targets:
        if supplied[name] != expected[name]["sha256"]:
            raise ValueError(f"upload checksum manifest disagrees for {name}")
    with (root / UPLOAD_INVENTORY).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if rows != config["inventory_rows"]:
        raise ValueError("upload inventory does not match the checked-in flat configuration")
    # The embedded original inventory and checksum manifest must retain their exact bytes.
    original = config["original_package"]
    if _sha256(root / "INVENTORY.csv") != original["inventory_file_sha256"]:
        raise ValueError("original INVENTORY.csv checksum mismatch")
    if _sha256(root / "SHA256SUMS.txt") != original["checksums_file_sha256"]:
        raise ValueError("original SHA256SUMS.txt checksum mismatch")
    originals = _read_sha256sums(root / "SHA256SUMS.txt")
    manifest_path = Path(config["original_manifest"])
    if not manifest_path.is_absolute():
        manifest_path = flat_config_path.resolve().parents[1] / manifest_path
    original_paths = {entry["path"] for entry in _manifest_entries(manifest_path)}
    if set(originals) != original_paths | {"INVENTORY.csv"}:
        raise ValueError("original checksum manifest paths do not match the 58-file release inventory")
    covered: set[str] = set()
    for entry in files:
        paths = entry["dataset_paths"]
        for dataset_path in paths:
            if dataset_path in covered:
                raise ValueError(f"duplicate reconstructed dataset path: {dataset_path}")
            covered.add(dataset_path)
        if entry["kind"] == "archive":
            with tarfile.open(root / entry["upload_path"], "r:gz") as archive:
                members = _safe_tar_members(archive)
                actual_members = {m.name for m in members if m.isfile()}
                if actual_members != set(paths):
                    raise ValueError(f"archive member map mismatch: {entry['upload_path']}")
    if covered != original_paths | {"INVENTORY.csv", "SHA256SUMS.txt"}:
        raise ValueError("flat upload does not map exactly to all original dataset files")
    return files


def reconstruct_flat_upload(
    upload_root: Path,
    output_root: Path,
    flat_config_path: Path = FLAT_CONFIG,
    manifest_path: Path = DEFAULT_MANIFEST,
    package_config_path: Path = DEFAULT_PACKAGE_CONFIG,
    *,
    hardlink: bool = False,
) -> list[tuple[Path, Path]]:
    """Safely reconstruct and validate the original hierarchical 60-file dataset."""
    entries = validate_flat_upload(upload_root, flat_config_path)
    if output_root.exists() and any(output_root.iterdir()):
        raise FileExistsError(f"refusing to overwrite non-empty reconstruction directory: {output_root}")
    output_root.mkdir(parents=True, exist_ok=True)
    root = output_root.resolve(strict=True)
    source = upload_root.resolve(strict=True)
    created: list[Path] = []
    try:
        for entry in entries:
            uploaded = source / entry["upload_path"]
            if entry["kind"] == "archive":
                with tarfile.open(uploaded, "r:gz") as archive:
                    members = _safe_tar_members(archive)
                    for member in members:
                        destination = root / _relative_path(member.name, "archive member")
                        if not destination.resolve(strict=False).is_relative_to(root):
                            raise ValueError(f"archive member escapes reconstruction root: {member.name}")
                        if member.isdir():
                            destination.mkdir(parents=True, exist_ok=True)
                            continue
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        extracted = archive.extractfile(member)
                        if extracted is None:
                            raise ValueError(f"could not extract archive member {member.name}")
                        with extracted, destination.open("xb") as target:
                            shutil.copyfileobj(extracted, target)
                        created.append(destination)
            else:
                destination = root / _relative_path(entry["dataset_paths"][0], "dataset destination")
                destination.parent.mkdir(parents=True, exist_ok=True)
                if hardlink:
                    os.link(uploaded, destination)
                else:
                    shutil.copy2(uploaded, destination)
                created.append(destination)
        # The upload retains the original sidecars as flat root files.
        for name in ("INVENTORY.csv", "SHA256SUMS.txt"):
            target = root / name
            if not target.exists():
                shutil.copy2(source / name, target)
                created.append(target)
        files = validate_public_package(root, manifest_path, package_config_path)
        return files
    except Exception:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise


def build_flat_upload(
    source_root: Path,
    upload_root: Path,
    config_path: Path = DEFAULT_PACKAGE_CONFIG,
    manifest_path: Path = DEFAULT_MANIFEST,
    output_config_path: Path = FLAT_CONFIG,
) -> dict:
    """Create a storage-efficient flat package from the authoritative 60-file tree."""
    package = _read_package_config(config_path)
    rows = _manifest_entries(manifest_path)
    # Verify all manifest data and sidecars while deliberately ignoring harmless
    # workstation metadata such as .DS_Store in the source directory.
    load_and_validate(source_root, manifest_path,
                      {row["path"]: package["destinations"][row["path"]] for row in rows})
    source = source_root.resolve(strict=True)
    for name, size_key, hash_key in (
        (package["inventory_file"], "inventory_file_bytes", "inventory_file_sha256"),
        (package["checksums_file"], "checksums_file_bytes", "checksums_file_sha256"),
    ):
        path = source / name
        if not path.is_file() or path.stat().st_size != int(package[size_key]) or _sha256(path) != package[hash_key]:
            raise ValueError(f"source package sidecar is missing or invalid: {name}")
    expected = {row["path"]: row for row in rows}
    expected["INVENTORY.csv"] = {"path": "INVENTORY.csv", "bytes": package["inventory_file_bytes"], "sha256": package["inventory_file_sha256"]}
    expected["SHA256SUMS.txt"] = {"path": "SHA256SUMS.txt", "bytes": package["checksums_file_bytes"], "sha256": package["checksums_file_sha256"]}
    if upload_root.exists() and any(upload_root.iterdir()):
        raise FileExistsError(f"refusing to overwrite non-empty upload directory: {upload_root}")
    upload_root.mkdir(parents=True, exist_ok=True)
    root = source_root.resolve(strict=True)
    upload = upload_root.resolve(strict=True)
    files: list[dict] = []
    human_paths = sorted(name for name in expected if name.startswith("human-reference/"))
    script_paths = sorted(name for name in expected if name.startswith("scripts/"))
    groups = [("human-reference.tar.gz", human_paths), ("scripts.tar.gz", script_paths)]
    archived = set(human_paths + script_paths)
    try:
        for upload_name, members in groups:
            target = upload / upload_name
            with tarfile.open(target, "w:gz", compresslevel=9) as archive:
                for name in members:
                    path = root / name
                    info = archive.gettarinfo(str(path), arcname=name)
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    info.mtime = 0
                    with path.open("rb") as stream:
                        archive.addfile(info, stream)
            files.append({"upload_path": upload_name, "kind": "archive", "dataset_paths": members,
                          "size_bytes": target.stat().st_size, "sha256": _sha256(target)})
        for name in sorted(expected):
            if name in archived:
                continue
            source = root / name
            upload_name = Path(name).name if name.startswith("data/") else name
            if Path(upload_name).name != upload_name:
                raise ValueError(f"non-flat upload file path: {upload_name}")
            target = upload / upload_name
            if target.exists():
                raise ValueError(f"duplicate flat upload filename: {upload_name}")
            os.link(source, target)
            files.append({"upload_path": upload_name, "kind": "file", "dataset_paths": [name],
                          "size_bytes": target.stat().st_size, "sha256": _sha256(target)})
        files.sort(key=lambda entry: entry["upload_path"])
        rows_out = [{"upload_path": e["upload_path"], "kind": e["kind"], "size_bytes": str(e["size_bytes"]),
                     "sha256": e["sha256"], "dataset_paths": json.dumps(e["dataset_paths"], separators=(",", ":"))}
                    for e in files]
        with (upload / UPLOAD_INVENTORY).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["upload_path", "kind", "size_bytes", "sha256", "dataset_paths"])
            writer.writeheader()
            writer.writerows(rows_out)
        inventory_entry = {"upload_path": UPLOAD_INVENTORY, "kind": "manifest", "dataset_paths": [],
                           "size_bytes": (upload / UPLOAD_INVENTORY).stat().st_size,
                           "sha256": _sha256(upload / UPLOAD_INVENTORY)}
        checksum_targets = files + [inventory_entry]
        with (upload / UPLOAD_CHECKSUMS).open("w", encoding="utf-8", newline="\n") as stream:
            for entry in sorted(checksum_targets, key=lambda item: item["upload_path"]):
                stream.write(f"{entry['sha256']}  {entry['upload_path']}\n")
        checksum_entry = {"upload_path": UPLOAD_CHECKSUMS, "kind": "manifest", "dataset_paths": [],
                          "size_bytes": (upload / UPLOAD_CHECKSUMS).stat().st_size,
                          "sha256": _sha256(upload / UPLOAD_CHECKSUMS)}
        original_package = {
            "inventory_file_sha256": package["inventory_file_sha256"],
            "checksums_file_sha256": package["checksums_file_sha256"],
            "manifest_entries": package["manifest_entries"],
            "record_file_count": package["record_file_count"],
            "total_bytes": package["total_bytes"],
        }
        config = {
            "schema_version": "m6-zenodo-flat-upload/1",
            "publication_status": "prepared_not_published", "doi": None,
            "original_manifest": (
                "data_manifests/zenodo-v1-public-inventory.csv"
                if manifest_path.resolve() == DEFAULT_MANIFEST.resolve()
                else str(manifest_path.resolve())
            ), "original_package": original_package,
            "record_file_count": len(files) + 2,
            "total_bytes": sum(item["size_bytes"] for item in files) + inventory_entry["size_bytes"] + checksum_entry["size_bytes"],
            "files": files, "upload_inventory": inventory_entry, "upload_checksums": checksum_entry,
            "inventory_rows": rows_out,
        }
        output_config_path.parent.mkdir(parents=True, exist_ok=True)
        output_config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        validate_flat_upload(upload, output_config_path)
        return config
    except Exception:
        # The directory is newly created by this function; source hardlinks are safe to unlink.
        for path in upload.iterdir():
            if path.is_file() or path.is_symlink():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
        raise
