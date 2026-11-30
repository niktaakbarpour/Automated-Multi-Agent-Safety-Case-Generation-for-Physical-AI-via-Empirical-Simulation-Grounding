"""Compact classification plus separate transfer cohort composite (F06 combined)."""
from .render import render
FIGURE_ID = 'F06_combined'
def generate(repo_root, output_dir, presentation=False):
    return render(FIGURE_ID, repo_root, output_dir, presentation)
