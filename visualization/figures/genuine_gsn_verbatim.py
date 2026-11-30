"""Programmatic entry point for the full-statement GSN supplementary figure."""
from .render import render
FIGURE_ID = "F11V"
def generate(repo_root, output_dir, presentation=False, **inputs):
    """Generate this figure from the authoritative repository and optional input bindings."""
    return render(FIGURE_ID, repo_root, output_dir, presentation, **inputs)
