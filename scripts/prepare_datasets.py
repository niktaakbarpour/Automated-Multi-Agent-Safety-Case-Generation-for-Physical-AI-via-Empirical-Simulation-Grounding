"""Validate a locally obtained M6 dataset against its JSON manifest."""

import argparse
import hashlib
import json
from pathlib import Path


def validate(data_root: Path, manifest_path: Path) -> list[str]:
    root = data_root.resolve(strict=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("files")
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest must contain a non-empty 'files' list")

    errors = []
    seen = set()
    for entry in entries:
        relative = Path(entry.get("path", ""))
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            errors.append(f"invalid relative path: {entry.get('path', '')}")
            continue
        if relative in seen:
            errors.append(f"duplicate manifest path: {relative.as_posix()}")
            continue
        seen.add(relative)
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            errors.append(f"path escapes data root: {relative.as_posix()}")
            continue
        if not path.is_file():
            errors.append(f"missing file: {relative.as_posix()}")
            continue
        expected_size = entry.get("size_bytes")
        expected_digest = entry.get("sha256")
        if not isinstance(expected_size, int) or expected_size < 0:
            errors.append(f"invalid size_bytes: {relative.as_posix()}")
            continue
        if not isinstance(expected_digest, str) or len(expected_digest) != 64:
            errors.append(f"invalid sha256: {relative.as_posix()}")
            continue
        if path.stat().st_size != expected_size:
            errors.append(f"size mismatch: {relative.as_posix()}")
            continue
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected_digest.lower():
            errors.append(f"SHA-256 mismatch: {relative.as_posix()}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    errors = validate(args.data_root, args.manifest)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("PASS: every dataset file matches its manifest size and SHA-256")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
