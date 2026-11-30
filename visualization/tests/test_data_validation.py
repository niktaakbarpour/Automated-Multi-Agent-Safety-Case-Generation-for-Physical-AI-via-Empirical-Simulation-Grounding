from visualization.figures.render import csvrows
from pathlib import Path
from types import SimpleNamespace

def test_source_counts(repo_root):
 p=repo_root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/CASE_ASSESSMENTS.csv'
 rows=csvrows(p)
 assert len(rows)==216
 assert sum(r['final_assessment']=='correct_and_verified_complete' for r in rows)==133
 assert sum(r['final_assessment']=='correct_abstention' for r in rows)==71
 assert sum(r['final_assessment']=='evaluation_unavailable' for r in rows)==12

def _fake_repo(root):
 for rel in __import__('visualization.validate_data',fromlist=['VALIDATORS']).VALIDATORS:
  p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('# test validator\n')

def test_saved_result_validators_accept_absolute_and_relative_roots(tmp_path,monkeypatch):
 from visualization.validate_data import validate_repository,VALIDATORS
 root=tmp_path/'checkout';_fake_repo(root);monkeypatch.chdir(tmp_path)
 calls=[]
 def runner(command,cwd):
  calls.append((Path(command[1]),Path(cwd)));return SimpleNamespace(returncode=0)
 messages=[]
 assert validate_repository(Path('checkout'),runner=runner,emit=messages.append)==0
 assert all(script.is_absolute() and cwd==root.resolve() for script,cwd in calls)
 calls.clear()
 assert validate_repository(root.resolve(),runner=runner,emit=messages.append)==0
 assert len(calls)==len(VALIDATORS)

def test_missing_required_validator_fails_closed(tmp_path):
 from visualization.validate_data import validate_repository,VALIDATORS
 root=tmp_path/'checkout';_fake_repo(root);(root/VALIDATORS[0]).unlink();messages=[]
 result=validate_repository(root,runner=lambda *a,**k:SimpleNamespace(returncode=0),emit=messages.append)
 assert result!=0 and any('UNAVAILABLE' in x for x in messages)

def test_failed_saved_result_validator_is_reported(tmp_path):
 from visualization.validate_data import validate_repository
 root=tmp_path/'checkout';_fake_repo(root);messages=[]
 def runner(command,cwd):
  return SimpleNamespace(returncode=4 if command[1].endswith('validate_public_results.py') else 0)
 assert validate_repository(root,runner=runner,emit=messages.append)!=0
 assert any('validate_public_results.py FAIL' in x for x in messages)
