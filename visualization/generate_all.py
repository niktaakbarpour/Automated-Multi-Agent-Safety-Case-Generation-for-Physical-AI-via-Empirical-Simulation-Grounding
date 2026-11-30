"""Generate all figures or a selected figure from a source checkout."""
import argparse,shutil
from pathlib import Path
from .figures.render import render
from .common import sha,git_commit
ALIASES={'F01':'F01_framework_architecture','F02':'F02_critic_workflow','F03':'F03_retrieval_performance','F04':'F04_retrieval_outcomes','F05':'F05_checker_transfer','F06':'F06_checker_classification','F06_combined':'F06_combined_checker_results','F07':'F07_controlled_fall_trajectory','F08':'F08_critic_mutation_heatmaps','F09':'F09_critic_tradeoff','F10':'F10_revision_outcome_matrix','F11':'F11_genuine_GSN','F11V':'F11_genuine_GSN_verbatim','F11_OBJ1':'F11_object_cream_cheese','F11_OBJ2':'F11_object_ketchup','F11_OBJ3':'F11_object_orange_juice','F11_OBJ4':'F11_object_milk','F11_OBJ5':'F11_object_butter','F12':'F12_GSN_revision_comparison','F13':'F13_retrieval_planning_remediation'}
IDS=['F01','F02','F03','F04','F05','F06','F06_combined','F07','F08','F09','F10','F11','F11V','F11_OBJ1','F11_OBJ2','F11_OBJ3','F11_OBJ4','F11_OBJ5','F12','F13']
def main():
 p=argparse.ArgumentParser();p.add_argument('--repo-root',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--figure',choices=IDS);p.add_argument('--presentation',action='store_true');p.add_argument('--rq4-detail-root',type=Path);p.add_argument('--trajectory-csv',type=Path);p.add_argument('--approved-labels-csv',type=Path);a=p.parse_args(); ids=[a.figure] if a.figure else IDS
 for fid in ids:
  tmp=a.output_dir/'_tmp'; status=render(fid,a.repo_root,tmp,a.presentation,a.rq4_detail_root,a.trajectory_csv,a.approved_labels_csv)
  if status=='blocked':
   base=ALIASES.get(fid,fid)
   shutil.copy2(tmp/f'{fid}.data.json',a.output_dir/f'{base}.data.json');shutil.copy2(tmp/f'{fid}.provenance.json',a.output_dir/f'{base}.provenance.json');print(fid,'BLOCKED: required source input unavailable');continue
  base=ALIASES.get(fid,fid)
  for ext,folder in [('pdf','pdf'),('svg','svg'),('png','png')]:
   dest=a.output_dir/folder;dest.mkdir(parents=True,exist_ok=True);shutil.copy2(tmp/f'{fid}.{ext}',dest/f'{base}.{ext}')
  for suffix in ['data.json','provenance.json']:shutil.copy2(tmp/f'{fid}.{suffix}',a.output_dir/f'{ALIASES.get(fid,fid)}.{suffix}')
  print(fid,status)
 shutil.rmtree(a.output_dir/'_tmp',ignore_errors=True)
 # Aggregate per-figure provenance and actual artifact checksums for this render set.
 entries=[]
 for fid in ids:
  base=ALIASES.get(fid,fid); pp=a.output_dir/f'{base}.provenance.json'
  if pp.exists():
   import json
   rec=json.loads(pp.read_text()); rec['outputs']=[{'path':str(q.relative_to(a.output_dir)),'sha256':sha(q)} for q in sorted(a.output_dir.rglob(base+'.*')) if q.is_file() and q.suffix in ('.pdf','.svg','.png')];entries.append(rec)
 aggregate={'source_commit':git_commit(a.repo_root),'figures':entries}
 prov=a.output_dir/'provenance';prov.mkdir(parents=True,exist_ok=True);(prov/'figure_manifest.json').write_text(json.dumps(aggregate,indent=2)+'\n')
if __name__=='__main__':main()
