"""Source discovery, provenance, and deterministic rendering helpers."""
from pathlib import Path
import hashlib, json, subprocess
from .style import apply
ROOT_DEFAULT = Path.cwd()
OUT_DEFAULT = Path('figures/generated')
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def source_paths(root):
    return {
      'rq1':'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1',
      'ablations':'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/ABLATION_RESULTS.md',
      'rq2':'evaluation/m4_20261127/rq2/task7c_retrospective',
      'transfer':'evaluation/m4_20261127/rq2/expanded_evaluation',
      'rq3':'evaluation/m4_20261127/rq3',
      'rq4':'evaluation/m4_20261127/rq4/finalized_results',
      'gsn':'evaluation/m4_20261127/integration/task8a_r1v3',
      'checker_dev':'evaluation/r1_v3_generalization/summary.json'}
def git_commit(root):
    try:return subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    except Exception:return 'unknown'
def save(fig, figid, out, presentation=False):
    out=Path(out); apply(presentation)
    # Renderers set panel geometry explicitly; tight_layout can distort custom
    # alluvial ribbons, shared colorbars, and carefully aligned multi-panels.
    for ext in ('pdf','svg','png'):
        dest=out/f'{figid}.{ext}'; dest.parent.mkdir(parents=True,exist_ok=True)
        fig.savefig(dest,dpi=600 if ext=='png' else None,bbox_inches='tight',metadata={'Creator':'reproducible visualization package'})
    import matplotlib.pyplot as plt; plt.close(fig)
