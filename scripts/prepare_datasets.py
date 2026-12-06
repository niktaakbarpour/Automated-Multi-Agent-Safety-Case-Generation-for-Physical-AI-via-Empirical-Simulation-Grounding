"""Download, validate, and stage the public M6 dataset package.

The generic local manifest format remains JSON with a ``files`` array whose
entries contain ``path``, ``size_bytes``, ``sha256``, and optional
``destination``. The checked-in Zenodo release inventory is CSV with
``file``, ``bytes``, and ``sha256`` columns. Zenodo download is opt-in and
requires the DOI of a published record; this module never invents a DOI.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


CHUNK_BYTES = 1024 * 1024
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "data_manifests/zenodo-v1-public-inventory.csv"
DEFAULT_PACKAGE_CONFIG = ROOT / "data_manifests/zenodo-v1-public-package.json"
USER_AGENT = "M6-Dataset-Preparation/1.0"


def _relative_path(raw: object, label: str) -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"{label} must be a non-empty relative path")
    path = Path(raw)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"{label} must stay within its root: {raw}")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK_BYTES), b""):
            digest.update(block)
    return digest.hexdigest()


def _manifest_entries(manifest_path: Path) -> list[dict[str, object]]:
    """Read the existing JSON manifest or an inventory CSV."""
    try:
        if manifest_path.suffix.lower() == ".csv":
            with manifest_path.open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                if not {"file", "bytes", "sha256"}.issubset(reader.fieldnames or ()):
                    raise ValueError("CSV inventory must have file, bytes, and sha256 columns")
                raw_entries = [
                    {"path": row["file"], "size_bytes": row["bytes"], "sha256": row["sha256"]}
                    for row in reader
                ]
        else:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            raw_entries = data.get("files") if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read dataset manifest {manifest_path}: {exc}") from exc
    if not isinstance(raw_entries, list) or not raw_entries:
        raise ValueError("manifest must contain a non-empty file list")
    if any(not isinstance(entry, dict) for entry in raw_entries):
        raise ValueError("each manifest file entry must be an object/row")
    return raw_entries


def load_and_validate(
    data_root: Path,
    manifest_path: Path,
    destination_map: dict[str, str] | None = None,
) -> list[tuple[Path, Path]]:
    """Return validated (source, relative destination) pairs or raise ValueError."""
    try:
        root = data_root.resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"cannot read dataset root {data_root}: {exc}") from exc
    entries = _manifest_entries(manifest_path)
    failures: list[str] = []
    validated: list[tuple[Path, Path]] = []
    sources: set[Path] = set()
    destinations: set[Path] = set()
    seen_names: set[str] = set()

    for index, entry in enumerate(entries):
        label = f"files[{index}]"
        try:
            relative = _relative_path(entry.get("path"), f"{label}.path")
            name = relative.as_posix()
            raw_destination = (destination_map or {}).get(name, entry.get("destination", name))
            target_relative = _relative_path(raw_destination, f"{label}.destination")
        except ValueError as exc:
            failures.append(str(exc))
            continue
        if name in seen_names:
            failures.append(f"duplicate source path: {name}")
            continue
        seen_names.add(name)
        if relative in sources:
            failures.append(f"duplicate source path: {name}")
            continue
        if target_relative in destinations:
            failures.append(f"duplicate destination: {target_relative.as_posix()}")
            continue
        sources.add(relative)
        destinations.add(target_relative)

        try:
            resolved = (root / relative).resolve(strict=True)
        except OSError:
            failures.append(f"missing file: {name}")
            continue
        if not resolved.is_relative_to(root):
            failures.append(f"source escapes data root: {name}")
            continue
        if not resolved.is_file():
            failures.append(f"not a regular file: {name}")
            continue
        raw_size = entry.get("size_bytes", entry.get("bytes"))
        try:
            size = int(raw_size)
        except (TypeError, ValueError):
            failures.append(f"invalid byte size: {name}")
            continue
        if isinstance(raw_size, bool) or size < 0 or str(size) != str(raw_size).strip():
            failures.append(f"invalid byte size: {name}")
            continue
        checksum = entry.get("sha256")
        if not isinstance(checksum, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", checksum):
            failures.append(f"invalid sha256: {name}")
            continue
        actual_size = resolved.stat().st_size
        if actual_size != size:
            failures.append(f"size mismatch: {name} (expected {size}, got {actual_size})")
            continue
        if _sha256(resolved) != checksum.lower():
            failures.append(f"SHA-256 mismatch: {name}")
            continue
        validated.append((resolved, target_relative))

    if destination_map is not None:
        unknown = set(destination_map) - seen_names
        if unknown:
            failures.append("destination map contains unknown file paths: " + ", ".join(sorted(unknown)))
    if failures:
        raise ValueError("dataset validation failed:\n" + "\n".join(f"- {item}" for item in failures))
    return validated


def _read_package_config(config_path: Path) -> dict[str, object]:
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read package configuration {config_path}: {exc}") from exc
    if not isinstance(config, dict) or config.get("schema_version") != "m6-zenodo-dataset-package/1":
        raise ValueError("unsupported Zenodo package configuration")
    status = config.get("publication_status")
    if status not in {"prepared_not_published", "published"}:
        raise ValueError("unsupported Zenodo publication status")
    if config.get("doi") is not None and not isinstance(config.get("doi"), str):
        raise ValueError("configured DOI must be a string or null")
    if status == "published" and not config.get("doi"):
        raise ValueError("published package configuration requires the verified DOI")
    return config


def _read_sha256sums(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError(f"missing SHA256SUMS.txt: {exc}") from exc
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+[* ]?(.+)", line)
        if not match:
            raise ValueError(f"invalid SHA256SUMS.txt line {number}")
        name = _relative_path(match.group(2), f"SHA256SUMS.txt line {number}").as_posix()
        if name in result:
            raise ValueError(f"duplicate SHA256SUMS.txt entry: {name}")
        result[name] = match.group(1).lower()
    return result


def validate_public_package(
    data_root: Path,
    manifest_path: Path = DEFAULT_MANIFEST,
    package_config_path: Path = DEFAULT_PACKAGE_CONFIG,
) -> list[tuple[Path, Path]]:
    """Validate every configured package file and both manifest layers without extraction."""
    config = _read_package_config(package_config_path)
    if manifest_path.name != str(config.get("inventory")):
        raise ValueError("manifest path does not match the inventory pinned in package configuration")
    rows = _manifest_entries(manifest_path)
    entries = {str(row["path"]): row for row in rows}
    if len(entries) != len(rows) or len(entries) != config.get("manifest_entries"):
        raise ValueError("public inventory file count does not match package configuration")
    destinations = config.get("destinations")
    expected_names = set(entries) | {str(config.get("inventory_file")), str(config.get("checksums_file"))}
    if not isinstance(destinations, dict) or set(destinations) != expected_names:
        raise ValueError("package path map must cover every public package file exactly")
    normalized_destinations = {
        name: _relative_path(value, f"destination for {name}") for name, value in destinations.items()
    }
    if len(set(normalized_destinations.values())) != len(normalized_destinations):
        raise ValueError("package path map contains duplicate destinations")

    root = data_root.resolve(strict=True)
    inventory_name = str(config["inventory_file"])
    checksum_name = str(config["checksums_file"])
    inventory_file = root / inventory_name
    checksum_file = root / checksum_name
    expected_inventory_sha = str(config["inventory_file_sha256"])
    expected_checksum_sha = str(config["checksums_file_sha256"])
    if not inventory_file.is_file() or _sha256(inventory_file) != expected_inventory_sha:
        raise ValueError("INVENTORY.csv is missing or does not match the prepared release manifest")
    if inventory_file.stat().st_size != int(config["inventory_file_bytes"]):
        raise ValueError("INVENTORY.csv byte size differs from package configuration")
    if not checksum_file.is_file() or _sha256(checksum_file) != expected_checksum_sha:
        raise ValueError("SHA256SUMS.txt is missing or does not match the prepared release manifest")
    if checksum_file.stat().st_size != int(config["checksums_file_bytes"]):
        raise ValueError("SHA256SUMS.txt byte size differs from package configuration")

    supplied_sums = _read_sha256sums(checksum_file)
    expected_sum_paths = set(entries) | {inventory_name}
    if set(supplied_sums) != expected_sum_paths:
        raise ValueError("SHA256SUMS.txt must cover every inventory file and INVENTORY.csv exactly")
    if len(supplied_sums) != int(config["checksum_entries"]):
        raise ValueError("checksum entry count does not match package configuration")
    if supplied_sums[inventory_name] != expected_inventory_sha:
        raise ValueError("SHA256SUMS.txt inventory checksum does not match checked-in manifest")
    for name, row in entries.items():
        if supplied_sums.get(name) != str(row.get("sha256", "")).lower():
            raise ValueError(f"SHA256SUMS.txt and inventory disagree for {name}")

    inventory_destinations = {
        name: destinations[name] for name in entries
    }
    files = load_and_validate(data_root, manifest_path, inventory_destinations)
    # Validate the checksummed inventory itself after the data rows are verified.
    files.append((inventory_file.resolve(strict=True), normalized_destinations[inventory_name]))
    files.append((checksum_file.resolve(strict=True), normalized_destinations[checksum_name]))
    expected_files = set(entries) | {inventory_name, checksum_name}
    actual_files: set[str] = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"public dataset package must not contain symlinks: {path.relative_to(root)}")
        if path.is_file():
            actual_files.add(path.relative_to(root).as_posix())
    if actual_files != expected_files:
        raise ValueError(
            "dataset directory must contain exactly the published package files; "
            f"missing={sorted(expected_files - actual_files)}; extra={sorted(actual_files - expected_files)}"
        )
    total_bytes = sum(int(row.get("bytes", row.get("size_bytes", 0))) for row in rows)
    total_bytes += inventory_file.stat().st_size + checksum_file.stat().st_size
    if total_bytes != int(config["total_bytes"]):
        raise ValueError(f"public package total byte count mismatch: {total_bytes}")
    if int(config["record_file_count"]) != len(rows) + 2:
        raise ValueError("package file count configuration is inconsistent")
    return files


def _normalize_doi(value: str) -> str:
    raw = value.strip()
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme in {"http", "https"}:
        if parsed.netloc.lower() not in {"doi.org", "www.doi.org"}:
            raise ValueError("DOI URL must use doi.org")
        raw = parsed.path.strip("/")
    match = re.fullmatch(r"10\.5281/zenodo\.(\d+)(?:\.v(\d+))?", raw, re.IGNORECASE)
    if not match:
        raise ValueError("expected a published Zenodo DOI such as 10.5281/zenodo.<record-id>")
    return raw.lower()


def _record_id(doi: str) -> str:
    return re.fullmatch(r"10\.5281/zenodo\.(\d+)(?:\.v\d+)?", doi).group(1)  # type: ignore[union-attr]


def _urlopen(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=60)


def _api_checksum(item: dict[str, object], name: str) -> tuple[str, str] | None:
    value = item.get("checksum")
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"(md5|sha256):[0-9a-fA-F]+", value):
        raise ValueError(f"unsupported Zenodo checksum format for {name}")
    algorithm, digest = value.split(":", 1)
    expected_length = 32 if algorithm == "md5" else 64
    if len(digest) != expected_length:
        raise ValueError(f"invalid Zenodo checksum length for {name}")
    return algorithm, digest.lower()


def _file_digest(path: Path, algorithm: str) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK_BYTES), b""):
            digest.update(block)
    return digest.hexdigest()


def download_zenodo(
    doi: str,
    data_root: Path,
    manifest_path: Path = DEFAULT_MANIFEST,
    package_config_path: Path = DEFAULT_PACKAGE_CONFIG,
    flat_upload_config_path: Path | None = None,
) -> list[tuple[Path, Path]]:
    """Download a published public record by DOI, checking every file before rename."""
    requested_doi = _normalize_doi(doi)
    config = _read_package_config(package_config_path)
    if config.get("publication_status") != "published":
        raise ValueError("the Zenodo candidate is not marked published; a reserved DOI is not downloadable yet")
    configured_doi = config.get("doi")
    if configured_doi is None or _normalize_doi(str(configured_doi)) != requested_doi:
        raise ValueError("requested DOI differs from the DOI recorded for this dataset version")
    rows = _manifest_entries(manifest_path)
    if len(rows) != int(config["manifest_entries"]):
        raise ValueError("inventory count does not match package configuration")

    root = data_root.resolve(strict=False)
    expected: dict[str, tuple[int, str]] = {}
    flat_config = None
    if flat_upload_config_path is not None:
        from scripts.zenodo_flat_package import UPLOAD_CHECKSUMS, UPLOAD_INVENTORY, _load_flat_config
        flat_config = _load_flat_config(flat_upload_config_path)
        if flat_config.get("publication_status") != "published":
            raise ValueError("the flat Zenodo candidate is not marked published; a reserved DOI is not downloadable yet")
        if flat_config.get("doi") is None or _normalize_doi(str(flat_config["doi"])) != requested_doi:
            raise ValueError("requested DOI differs from the DOI recorded for the flat dataset version")
        for entry in flat_config["files"]:
            expected[entry["upload_path"]] = (int(entry["size_bytes"]), str(entry["sha256"]).lower())
        for entry in (flat_config["upload_inventory"], flat_config["upload_checksums"]):
            expected[entry["upload_path"]] = (int(entry["size_bytes"]), str(entry["sha256"]).lower())
    else:
        for row in rows:
            name = _relative_path(row.get("path"), "inventory file path").as_posix()
            expected[name] = (int(row.get("bytes", row.get("size_bytes"))), str(row["sha256"]).lower())
        inventory_name = str(config["inventory_file"])
        checksum_name = str(config["checksums_file"])
        expected[inventory_name] = (int(config["inventory_file_bytes"]), str(config["inventory_file_sha256"]))
        expected[checksum_name] = (int(config["checksums_file_bytes"]), str(config["checksums_file_sha256"]))

    api_url = f"https://zenodo.org/api/records/{_record_id(requested_doi)}"
    try:
        with _urlopen(api_url) as response:
            record = json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
        raise ValueError(f"could not retrieve published Zenodo record for {requested_doi}: {exc}") from exc
    if not isinstance(record, dict):
        raise ValueError("Zenodo record response is not a JSON object")
    if record.get("state") != "done" or record.get("submitted") is not True:
        raise ValueError("Zenodo record is not in a submitted, published state")
    actual_doi = record.get("doi")
    if not isinstance(actual_doi, str) or _normalize_doi(actual_doi) != requested_doi:
        raise ValueError("Zenodo record DOI does not match the requested dataset DOI")
    metadata = record.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise ValueError("Zenodo record metadata is malformed")
    if flat_config is None:
        expected_version = config["version"]
        if metadata.get("version") != expected_version:
            raise ValueError("Zenodo record version does not match the checked-in public dataset manifest")
        title = str(metadata.get("title", ""))
        if not title.startswith("Automated Multi-Agent Safety-Case Generation for Physical AI"):
            raise ValueError("Zenodo record title does not identify this project dataset")
    else:
        record_metadata = flat_config.get("zenodo_record_metadata")
        if not isinstance(record_metadata, dict):
            raise ValueError("flat upload config lacks the verified published Zenodo metadata")
        if config.get("zenodo_record_metadata") != record_metadata:
            raise ValueError("original and flat package configs disagree on the published Zenodo metadata")
        for field in ("title", "version", "access_right"):
            if metadata.get(field) != record_metadata.get(field):
                raise ValueError(f"Zenodo record {field} differs from the verified record metadata")
        actual_license = metadata.get("license") or {}
        if not isinstance(actual_license, dict) or actual_license.get("id") != record_metadata.get("license_id"):
            raise ValueError("Zenodo record license differs from the verified record metadata")
        creators = metadata.get("creators")
        expected_creators = record_metadata.get("creators")
        if not isinstance(creators, list) or not isinstance(expected_creators, list) or len(creators) != len(expected_creators):
            raise ValueError("Zenodo record creators differ from the verified publication metadata")
        for actual, expected_creator in zip(creators, expected_creators):
            if not isinstance(actual, dict) or actual.get("name") != expected_creator.get("name"):
                raise ValueError("Zenodo creator name or author order differs from the verified publication metadata")
            actual_affiliation = actual.get("affiliation") or []
            expected_affiliation = expected_creator.get("affiliation") or []
            if isinstance(actual_affiliation, str):
                actual_affiliation = [actual_affiliation]
            if isinstance(expected_affiliation, str):
                expected_affiliation = [expected_affiliation]
            if actual_affiliation != expected_affiliation:
                raise ValueError("Zenodo creator affiliation differs from the verified publication metadata")
    api_files = record.get("files")
    if not isinstance(api_files, list):
        raise ValueError("Zenodo record response has no file list")
    api_by_name: dict[str, dict[str, object]] = {}
    for item in api_files:
        if not isinstance(item, dict) or not isinstance(item.get("key"), str):
            raise ValueError("Zenodo record contains a malformed file entry")
        key = str(item["key"])
        if key in api_by_name:
            raise ValueError(f"Zenodo record contains duplicate file key: {key}")
        api_by_name[key] = item
    if set(api_by_name) != set(expected):
        missing = sorted(set(expected) - set(api_by_name))
        extra = sorted(set(api_by_name) - set(expected))
        raise ValueError(f"Zenodo record files differ from release manifest; missing={missing}; extra={extra}")
    if flat_config is not None:
        if len(api_by_name) != int(flat_config["record_file_count"]):
            raise ValueError("Zenodo record file count differs from the flat upload configuration")
        api_total_bytes = sum(int(item.get("size", -1)) for item in api_by_name.values())
        if api_total_bytes != int(flat_config["total_bytes"]):
            raise ValueError("Zenodo record total byte size differs from the flat upload configuration")

    root.mkdir(parents=True, exist_ok=True)
    for name, (size, checksum) in expected.items():
        item = api_by_name[name]
        try:
            api_size = int(item.get("size", -1))
        except (TypeError, ValueError):
            api_size = -1
        if api_size != size:
            raise ValueError(f"Zenodo file byte size disagrees with manifest: {name}")
        links = item.get("links") or {}
        url = links.get("self") if isinstance(links, dict) else None
        if not isinstance(url, str):
            raise ValueError(f"Zenodo file has no download link: {name}")
        parsed_url = urllib.parse.urlparse(url)
        hostname = (parsed_url.hostname or "").lower()
        if parsed_url.scheme != "https" or not (hostname == "zenodo.org" or hostname.endswith(".zenodo.org")):
            raise ValueError(f"refusing non-Zenodo file URL for {name}")
        relative = _relative_path(name, "Zenodo file key")
        target = root / relative
        try:
            resolved_target = target.resolve(strict=False)
        except OSError as exc:
            raise ValueError(f"cannot resolve destination for {name}: {exc}") from exc
        if not resolved_target.is_relative_to(root):
            raise ValueError(f"Zenodo file key escapes dataset root: {name}")
        if target.exists() or target.is_symlink():
            if target.is_file() and target.stat().st_size == size and _sha256(target) == checksum:
                api_checksum = _api_checksum(item, name)
                if api_checksum and _file_digest(target, api_checksum[0]) != api_checksum[1]:
                    raise ValueError(f"existing file disagrees with Zenodo checksum: {name}")
                continue
            raise FileExistsError(f"refusing to replace existing mismatched dataset file: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        if partial.exists() or partial.is_symlink():
            raise FileExistsError(f"remove incomplete download before retrying: {partial}")
        digest = hashlib.sha256()
        api_checksum = _api_checksum(item, name)
        remote_digest = hashlib.new(api_checksum[0]) if api_checksum else None
        byte_count = 0
        created_partial = False
        try:
            with _urlopen(url) as response:
                final_url = getattr(response, "geturl", None)
                resolved_url = final_url() if callable(final_url) else url
                resolved_host = (urllib.parse.urlparse(resolved_url).hostname or "").lower()
                if not (resolved_host == "zenodo.org" or resolved_host.endswith(".zenodo.org")):
                    raise ValueError(f"refusing redirected non-Zenodo file URL for {name}")
                with partial.open("xb") as output:
                    created_partial = True
                    while True:
                        block = response.read(CHUNK_BYTES)
                        if not block:
                            break
                        output.write(block)
                        digest.update(block)
                        if remote_digest is not None:
                            remote_digest.update(block)
                        byte_count += len(block)
            if byte_count != size:
                raise ValueError(f"download size mismatch for {name}: expected {size}, got {byte_count}")
            if digest.hexdigest() != checksum:
                raise ValueError(f"download SHA-256 mismatch for {name}")
            if remote_digest is not None and remote_digest.hexdigest() != api_checksum[1]:
                raise ValueError(f"download checksum differs from Zenodo record for {name}")
            partial.replace(target)
        except Exception:
            if created_partial:
                partial.unlink(missing_ok=True)
            raise

    if flat_upload_config_path is not None:
        from scripts.zenodo_flat_package import validate_flat_upload
        validate_flat_upload(data_root, flat_upload_config_path)
        return []
    return validate_public_package(data_root, manifest_path, package_config_path)


def prepare(files: list[tuple[Path, Path]], destination_root: Path, mode: str) -> None:
    """Create mappings only after validation; never replace an existing path."""
    destination_root.mkdir(parents=True, exist_ok=True)
    root = destination_root.resolve(strict=True)
    targets: list[tuple[Path, Path]] = []
    for source, relative in files:
        target = root / relative
        if not target.resolve(strict=False).is_relative_to(root):
            raise ValueError(f"destination escapes preparation root: {relative.as_posix()}")
        if target.exists() or target.is_symlink():
            raise ValueError(f"refusing to overwrite existing destination: {relative.as_posix()}")
        targets.append((source, target))
    created: list[Path] = []
    try:
        for source, target in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            if mode == "symlink":
                target.symlink_to(source)
            else:
                shutil.copy2(source, target)
            created.append(target)
    except OSError:
        for target in reversed(created):
            target.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True,
                        help="external directory for downloaded/extracted dataset files")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST,
                        help="CSV release inventory or existing JSON local manifest")
    parser.add_argument("--package-config", type=Path,
                        help="release metadata/config; enables full public-package validation and path mapping")
    parser.add_argument("--zenodo-doi", help="download only from this published Zenodo version DOI")
    parser.add_argument("--flat-upload-config", type=Path,
                        help="flat Zenodo upload layout config; validates/downloads it and enables reconstruction")
    parser.add_argument("--reconstruct-to", type=Path,
                        help="rebuild the original hierarchical dataset from a validated flat upload")
    parser.add_argument("--reconstruction-mode", choices=("copy", "hardlink"), default="copy",
                        help="file installation for --reconstruct-to (hardlink is storage-efficient on the same filesystem)")
    parser.add_argument("--prepare-to", type=Path,
                        help="optional experiment input root for validated relative destinations")
    parser.add_argument("--mode", choices=("symlink", "copy"), default="symlink",
                        help="mapping type when --prepare-to is provided (default: symlink)")
    args = parser.parse_args(argv)
    package_config = args.package_config
    if args.zenodo_doi and package_config is None:
        package_config = DEFAULT_PACKAGE_CONFIG
    try:
        if args.flat_upload_config:
            from scripts.zenodo_flat_package import FLAT_CONFIG, reconstruct_flat_upload, validate_flat_upload
            flat_config = args.flat_upload_config
            if args.zenodo_doi:
                download_zenodo(args.zenodo_doi, args.data_root, args.manifest, package_config or DEFAULT_PACKAGE_CONFIG,
                                flat_upload_config_path=flat_config)
                print(f"PASS: downloaded and validated flat public dataset DOI {args.zenodo_doi}")
            else:
                validate_flat_upload(args.data_root, flat_config)
                print("PASS: validated the flat Zenodo upload and upload-level checksums")
            if args.reconstruct_to:
                files = reconstruct_flat_upload(args.data_root, args.reconstruct_to, flat_config,
                                                args.manifest, package_config or DEFAULT_PACKAGE_CONFIG,
                                                hardlink=args.reconstruction_mode == "hardlink")
                print(f"PASS: reconstructed and validated {len(files)} original package files at {args.reconstruct_to}")
            else:
                files = []
        elif args.zenodo_doi:
            files = download_zenodo(args.zenodo_doi, args.data_root, args.manifest, package_config)
            print(f"PASS: downloaded and validated public dataset DOI {args.zenodo_doi}")
        elif package_config:
            files = validate_public_package(args.data_root, args.manifest, package_config)
            print("PASS: validated the M6 public dataset package and all checksums")
        else:
            files = load_and_validate(args.data_root, args.manifest)
            print(f"PASS: validated {len(files)} dataset files")
        if args.prepare_to:
            prepare(files, args.prepare_to, args.mode)
            print(f"PASS: mapped {len(files)} files to {args.prepare_to} using {args.mode}")
    except (OSError, ValueError, urllib.error.URLError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
