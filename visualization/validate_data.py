"""Run published saved-result validators (never repeats experimental work)."""
import argparse,subprocess,sys
from pathlib import Path
VALIDATORS=['evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/validate_publication.py','evaluation/m4_20261127/rq4/finalized_results/validate_public_results.py']
def main():
 p=argparse.ArgumentParser();p.add_argument('--repo-root',type=Path,required=True);a=p.parse_args();bad=0
 for rel in VALIDATORS:
  q=a.repo_root/rel
  if q.exists():
   r=subprocess.run([sys.executable,str(q)],cwd=a.repo_root);bad+=r.returncode!=0;print(rel,'PASS' if r.returncode==0 else 'FAIL')
  else:print(rel,'UNAVAILABLE')
 raise SystemExit(bool(bad))
if __name__=='__main__':main()
