"""Resolve local recording roots without committing workstation paths."""

import os
from pathlib import Path

from facts import load


def source_results_root(project: Path) -> Path:
    """Use M6_SOURCE_RESULTS, falling back to a configured portable path."""
    project = Path(project).resolve()
    config = load(project / "config/project.json")
    configured = config.get("source_results")
    supplied = os.environ.get("M6_SOURCE_RESULTS")
    value = supplied or configured
    if not value:
        raise RuntimeError(
            "recording inputs are not configured; set M6_SOURCE_RESULTS to the authorized "
            "recording root (containing summary.json and run_metadata.json)"
        )
    path = Path(value).expanduser()
    return (path if path.is_absolute() else project / path).resolve()
