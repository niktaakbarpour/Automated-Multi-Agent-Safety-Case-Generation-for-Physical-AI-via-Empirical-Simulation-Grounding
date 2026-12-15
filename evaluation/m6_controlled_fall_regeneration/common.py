"""Small shared helpers for the M6 controlled-fall regeneration package."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path


def source_path(path):
    """Resolve the public cohort's logical source paths at the point of access."""
    p = Path(path)
    if p.parts and p.parts[0] == "SOURCE_ROOT":
        root = os.environ.get("M6_SOURCE_ROOT")
        if not root or not Path(root).is_absolute() or ".." in p.parts:
            raise ValueError("M6_SOURCE_ROOT must be an absolute authorized source directory")
        return Path(root).joinpath(*p.parts[1:])
    return p


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_new_json(path, obj, private: bool = False) -> None:
    """Write JSON and refuse to replace an existing file.

    With private=True the file is created with mode 0600 in one exclusive
    open, so it is never readable by group or others, even briefly.
    """
    text = json.dumps(obj, indent=2, sort_keys=True, default=_jsonable) + "\n"
    if private:
        write_private_text(path, text)
        return
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


PRIVATE_FILE_MODE = 0o600
PRIVATE_DIR_MODE = 0o700


def write_private_text(path, text: str) -> None:
    """Create a new file with mode 0600; refuse to replace an existing one."""
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, PRIVATE_FILE_MODE)
    try:
        os.fchmod(fd, PRIVATE_FILE_MODE)  # independent of the caller's umask
        with os.fdopen(fd, "w") as stream:
            fd = None
            stream.write(text)
    finally:
        if fd is not None:
            os.close(fd)


def new_private_dir(path) -> Path:
    """Create a new, empty directory with mode 0700 for confidential output."""
    path = Path(path)
    if path.is_symlink():
        raise FileExistsError(f"refusing symlinked output path {path}")
    if path.exists():
        if not path.is_dir() or any(path.iterdir()):
            raise FileExistsError(f"refusing to write into nonempty or non-directory path {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.mkdir(mode=PRIVATE_DIR_MODE)
    os.chmod(path, PRIVATE_DIR_MODE)
    if path.stat().st_uid != os.getuid():
        raise PermissionError(f"{path} is not owned by the current user")
    return path


def is_private(path) -> bool:
    """True when path is owned by the current user and has no group/other bits."""
    st = Path(path).stat()
    return st.st_uid == os.getuid() and (st.st_mode & 0o077) == 0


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


def write_sha256sums(directory, private: bool = False) -> Path:
    directory = Path(directory)
    lines = []
    for p in sorted(directory.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            lines.append(f"{sha256_file(p)}  {p.relative_to(directory).as_posix()}")
    out = directory / "SHA256SUMS.txt"
    text = "\n".join(lines) + "\n"
    if private:
        write_private_text(out, text)
    else:
        out.write_text(text)
    return out


def read_sha256sums(path) -> dict:
    """Parse a SHA256SUMS.txt file into {relative_path: sha256}."""
    sums = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            digest, name = line.split("  ", 1)
            sums[name] = digest
    return sums
