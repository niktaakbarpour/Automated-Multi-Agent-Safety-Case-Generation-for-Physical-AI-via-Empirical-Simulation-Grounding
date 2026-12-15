"""Verify the simulator asset tree on disk against the original asset provenance.

CPU only, read-only. The original Task 8C runs recorded the SHA-256 of
`simulator_asset_manifest.json` (one entry per mesh, texture or other file
the simulator XML loads, with its path, size and SHA-256). This module:

1. checks that the manifest file itself has the recorded SHA-256;
2. hashes every asset listed in it and compares size and SHA-256;
3. checks that every `file=` reference in the simulator XML is listed, so no
   unmanifested dependency can change the simulation;
4. checks that every listed asset lies inside an asset root that the live
   interpreter actually loads from (LIBERO's configured assets directory or
   robosuite's packaged assets), so the verified files are the ones the
   recorder will use.

Any failure makes the tree unverified. The rules for steps 2 and 3 follow
evaluation/r1_v4/rag_evidence_database/variant_aware_expansion/identity.py.
"""
from __future__ import annotations

import hashlib
import json
import stat
import xml.etree.ElementTree as ET
from pathlib import Path

from common import sha256_file

MAX_REPORTED_FAILURES = 50

# Hestia exposes the same home tree through these two bind-mount names.
# No other path aliases are accepted implicitly.
FILESYSTEM_PATH_ALIASES = (
    ("/local/home", "/disk/0/home"),
    ("/disk/0/home", "/local/home"),
)


def _inside(path, root):
    """Path.is_relative_to without requiring Python 3.9."""
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _inside_live_root(path, roots, aliases=FILESYSTEM_PATH_ALIASES):
    """Check direct containment, or a known alias with per-object identity.

    ``path`` and ``roots`` are resolved paths. Bind mounts retain their
    respective lexical prefixes after ``Path.resolve()``, so an alias is only
    accepted when the corresponding roots are the same filesystem directory
    and this individual asset is the same filesystem object through both
    names. This does not accept arbitrary hard links or paths outside the
    explicitly paired mount prefixes.
    """
    for _, root in roots:
        if _inside(path, root):
            return True, False

    for source_prefix, target_prefix in aliases:
        for _, root in roots:
            root_text = str(root)
            if not root_text.startswith(target_prefix + "/"):
                continue
            alias_root = Path(source_prefix + root_text[len(target_prefix):])
            if not _inside(path, alias_root):
                continue
            try:
                root_stat = root.stat()
                alias_root_stat = alias_root.stat()
                if not stat.S_ISDIR(root_stat.st_mode) or (root_stat.st_dev, root_stat.st_ino) != \
                        (alias_root_stat.st_dev, alias_root_stat.st_ino):
                    continue
                relative = path.relative_to(alias_root)
                counterpart = root / relative
                path_stat = path.stat()
                counterpart_stat = counterpart.stat()
                if not stat.S_ISREG(path_stat.st_mode) or not stat.S_ISREG(counterpart_stat.st_mode):
                    continue
                if (path_stat.st_dev, path_stat.st_ino) == \
                        (counterpart_stat.st_dev, counterpart_stat.st_ino):
                    return True, True
            except (OSError, ValueError):
                continue
    return False, False


def live_asset_roots():
    """Asset roots the current interpreter's LIBERO and robosuite resolve to."""
    roots, errors = [], []
    try:
        from libero.libero import get_libero_path
        roots.append(("libero_assets", Path(get_libero_path("assets")).resolve()))
    except Exception as exc:  # report, never guess a root
        errors.append(f"libero assets root: {exc!r}")
    try:
        import robosuite
        roots.append(("robosuite_assets", (Path(robosuite.__file__).parent / "models" / "assets").resolve()))
    except Exception as exc:
        errors.append(f"robosuite assets root: {exc!r}")
    return roots, errors


def xml_file_references(xml_path):
    """Absolute, resolved paths of every file= reference in an MJCF file."""
    xml_path = Path(xml_path)
    root = ET.parse(xml_path).getroot()
    if root.findall(".//include"):
        raise ValueError("simulator XML uses <include>; nested dependencies are not covered")
    compiler = root.find("compiler")
    options = compiler.attrib if compiler is not None else {}
    refs = []
    for elem in root.iter():
        if "file" not in elem.attrib:
            continue
        p = Path(elem.attrib["file"])
        if not p.is_absolute():
            sub = options.get("meshdir" if elem.tag == "mesh" else "texturedir", "")
            p = xml_path.parent / sub / p
        refs.append(str(p.resolve()))
    return sorted(set(refs))


def verify_asset_tree(manifest_path, expected_manifest_sha256, xml_path, roots):
    """Return a report dict; report["verified"] is True only if every check passes."""
    manifest_path, xml_path = Path(manifest_path), Path(xml_path)
    report = {"manifest_path": str(manifest_path), "expected_manifest_sha256": expected_manifest_sha256,
              "live_roots": {name: str(path) for name, path in roots},
              "checks": {}, "failures": [], "verified": False}

    def fail(kind, detail):
        if len(report["failures"]) < MAX_REPORTED_FAILURES:
            report["failures"].append({"kind": kind, "detail": detail})
        report["failure_count"] = report.get("failure_count", 0) + 1

    if not manifest_path.is_file():
        fail("manifest_missing", str(manifest_path))
        return report
    actual = sha256_file(manifest_path)
    report["manifest_sha256"] = actual
    report["checks"]["manifest_sha256_matches"] = actual == expected_manifest_sha256
    if actual != expected_manifest_sha256:
        fail("manifest_hash_mismatch", actual)
        return report  # an unverified manifest cannot vouch for anything

    try:
        rows = json.loads(manifest_path.read_text())["assets"]
        if not isinstance(rows, list) or not rows:
            raise ValueError("no assets listed")
    except Exception as exc:
        fail("manifest_unreadable", repr(exc))
        return report

    by_path, digest = {}, hashlib.sha256()
    alias_identity_checks = 0
    for row in rows:
        try:
            p = Path(row["path"]).resolve()
            want_sha, want_bytes = row["sha256"], int(row["bytes"])
        except Exception as exc:
            fail("manifest_row_invalid", {"row": row, "error": repr(exc)})
            continue
        key = str(p)
        if key in by_path and by_path[key] != (want_sha, want_bytes):
            fail("conflicting_manifest_rows", key)
        by_path[key] = (want_sha, want_bytes)
        if roots:
            contained, via_alias = _inside_live_root(p, roots)
            alias_identity_checks += int(via_alias)
            if not contained:
                fail("asset_outside_live_roots", key)
        if not p.is_file():
            fail("asset_missing", key)
            continue
        size = p.stat().st_size
        if size != want_bytes:
            fail("asset_size_mismatch", {"path": key, "expected": want_bytes, "actual": size})
            continue
        sha = sha256_file(p)
        if sha != want_sha:
            fail("asset_hash_mismatch", {"path": key, "expected": want_sha, "actual": sha})
            continue
        digest.update(f"{key}\0{sha}\0{size}\n".encode())

    if not roots:
        fail("no_live_asset_roots", "could not resolve LIBERO or robosuite asset roots")

    try:
        refs = xml_file_references(xml_path)
        unmanifested = [r for r in refs if r not in by_path]
        for r in unmanifested:
            fail("unmanifested_xml_dependency", r)
        report["xml_file_references"] = len(refs)
    except Exception as exc:
        fail("xml_unreadable", repr(exc))

    report["assets_listed"] = len(rows)
    report["assets_unique"] = len(by_path)
    report["filesystem_alias_identity_checks"] = alias_identity_checks
    report["verified_asset_content_digest"] = digest.hexdigest()
    report["failure_count"] = report.get("failure_count", 0)
    report["verified"] = report["failure_count"] == 0
    return report
