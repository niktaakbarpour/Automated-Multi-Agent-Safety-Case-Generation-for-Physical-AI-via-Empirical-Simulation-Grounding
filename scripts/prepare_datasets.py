"""Validate an authorized M6 data package and map its files into a run tree.

The package manifest is JSON with a ``files`` array. Each entry has ``path``,
``size_bytes`` and ``sha256``; optional ``destination`` gives a path relative
to ``--prepare-to``. Without ``--prepare-to`` this command only validates.
Preparation creates verified symlinks by default so large recordings are not
duplicated. Use ``--mode copy`` only when a workflow requires physical copies.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path


CHUNK_BYTES = 1024 * 1024


def _relative_path(raw: object, label: str) -> Path:
    if not isinstance(raw, str) or not raw:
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


def load_and_validate(data_root: Path, manifest_path: Path) -> list[tuple[Path, Path]]:
    """Return validated (source, relative destination) pairs or raise ValueError."""
    try:
        root = data_root.resolve(strict=True)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read dataset root or manifest: {exc}") from exc
    entries = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest must contain a non-empty 'files' list")

    failures: list[str] = []
    validated: list[tuple[Path, Path]] = []
    sources: set[Path] = set()
    destinations: set[Path] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            failures.append(f"files[{index}] must be an object")
            continue
        try:
            relative = _relative_path(entry.get("path"), f"files[{index}].path")
            target_relative = _relative_path(
                entry.get("destination", relative.as_posix()),
                f"files[{index}].destination",
            )
        except ValueError as exc:
            failures.append(str(exc))
            continue
        if relative in sources:
            failures.append(f"duplicate source path: {relative.as_posix()}")
            continue
        if target_relative in destinations:
            failures.append(f"duplicate destination: {target_relative.as_posix()}")
            continue
        sources.add(relative)
        destinations.add(target_relative)
        source = root / relative
        try:
            resolved = source.resolve(strict=True)
        except OSError:
            failures.append(f"missing file: {relative.as_posix()}")
            continue
        if not resolved.is_relative_to(root):
            failures.append(f"source escapes data root: {relative.as_posix()}")
            continue
        if not resolved.is_file():
            failures.append(f"not a regular file: {relative.as_posix()}")
            continue
        size = entry.get("size_bytes")
        checksum = entry.get("sha256")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            failures.append(f"invalid size_bytes: {relative.as_posix()}")
            continue
        if not isinstance(checksum, str) or len(checksum) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in checksum
        ):
            failures.append(f"invalid sha256: {relative.as_posix()}")
            continue
        actual_size = resolved.stat().st_size
        if actual_size != size:
            failures.append(f"size mismatch: {relative.as_posix()} (expected {size}, got {actual_size})")
            continue
        actual_digest = _sha256(resolved)
        if actual_digest != checksum.lower():
            failures.append(f"SHA-256 mismatch: {relative.as_posix()}")
            continue
        validated.append((resolved, target_relative))
    if failures:
        raise ValueError("dataset validation failed:\n" + "\n".join(f"- {item}" for item in failures))
    return validated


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
                        help="root of the authorized, extracted dataset package")
    parser.add_argument("--manifest", type=Path, required=True,
                        help="package manifest containing file sizes and SHA-256 values")
    parser.add_argument("--prepare-to", type=Path,
                        help="optional experiment input root for manifest destinations")
    parser.add_argument("--mode", choices=("symlink", "copy"), default="symlink",
                        help="mapping type when --prepare-to is provided (default: symlink)")
    args = parser.parse_args(argv)
    try:
        files = load_and_validate(args.data_root, args.manifest)
        if args.prepare_to:
            prepare(files, args.prepare_to, args.mode)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: validated {len(files)} dataset files")
    if args.prepare_to:
        print(f"PASS: mapped {len(files)} files to {args.prepare_to} using {args.mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
