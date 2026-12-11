"""Small shared helpers for the M6 controlled-fall regeneration package."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_new_json(path, obj) -> None:
    """Write JSON atomically and refuse to replace an existing file."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, default=_jsonable) + "\n")
    os.replace(tmp, path)


def new_output_dir(path) -> Path:
    """Create an output directory that must not already contain anything."""
    path = Path(path)
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise FileExistsError(f"refusing to write into nonempty or non-directory path {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def _jsonable(value):
    try:
        import numpy as np
        if isinstance(value, np.generic):
            return value.item()
        if isinstance(value, np.ndarray):
            return value.tolist()
    except ImportError:
        pass
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    raise TypeError(f"not JSON serializable: {type(value)!r}")


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054):
    """Two-sided 95% Wilson score interval as proportions; None when total is 0."""
    if total <= 0:
        return None
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def write_sha256sums(directory) -> Path:
    directory = Path(directory)
    lines = []
    for p in sorted(directory.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            lines.append(f"{sha256_file(p)}  {p.relative_to(directory).as_posix()}")
    out = directory / "SHA256SUMS.txt"
    out.write_text("\n".join(lines) + "\n")
    return out
