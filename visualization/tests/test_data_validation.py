from visualization.figures.render import csvrows
from pathlib import Path

def test_source_counts(repo_root):
 p=repo_root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/CASE_ASSESSMENTS.csv'
 rows=csvrows(p)
 assert len(rows)==216
 assert sum(r['final_assessment']=='correct_and_verified_complete' for r in rows)==133
 assert sum(r['final_assessment']=='correct_abstention' for r in rows)==71
 assert sum(r['final_assessment']=='evaluation_unavailable' for r in rows)==12
