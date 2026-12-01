#!/usr/bin/env python3
"""Refresh checksums after the native PDF/PNG render step."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "supplementary_results"

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

files = {p.name: sha(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name != "MANIFEST.json"}
manifest = {
    "generator_sha256": sha(HERE / "build_supplementary_analysis.py"),
    "renderer_sha256": sha(HERE / "render_trajectory_figures.swift"),
    "output_files_sha256": files,
    "integrity_scope": "Derived publication artifacts; restricted Task 7C source files remain outside the repository.",
}
(OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
print(json.dumps({"files_sealed": len(files), "manifest": str(OUT / "MANIFEST.json")}, indent=2))
