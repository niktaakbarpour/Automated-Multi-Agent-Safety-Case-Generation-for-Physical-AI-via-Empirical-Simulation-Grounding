"""Generate one readable supplementary GSN figure for each protected object."""
from .render import render
FIGURE_IDS = ("F11_OBJ1", "F11_OBJ2", "F11_OBJ3", "F11_OBJ4", "F11_OBJ5")
def generate(repo_root, output_dir, presentation=False, **inputs):
    """Generate all five source-ordered object graphs as separate compact figures."""
    return [render(figure_id, repo_root, output_dir, presentation, **inputs) for figure_id in FIGURE_IDS]
