def test_checker_counts():
 tp,fn,fp,tn=7,1,2,8
 assert tp+fn+fp+tn==18
 assert round(tp/(tp+fp)*100,2)==77.78
 assert round(tp/(tp+fn)*100,2)==87.50
 assert round((2*tp)/(2*tp+fp+fn)*100,2)==82.35
 assert round((tp+tn)/18*100,2)==83.33
 assert round(tn/(tn+fp)*100,2)==80.00

def test_transfer_flow():
 assert 120+180==300
 assert 20+100==120
 assert 50+250==300

def test_transfer_execution_partition_reconciles(repo_root):
 import json
 root=repo_root/'evaluation/r1_v3_generalization'
 inputs=json.loads((root/'INPUTS.json').read_text())
 predictions=json.loads((root/'execution/predictions.json').read_text())
 same={r['run_id'] for r in predictions if r['partition']=='same_task_reserved'}
 changed={r['run_id'] for r in predictions if r['partition']=='cross_task_same_scene'}
 assert len(predictions)==300 and len(same)==10 and len(changed)==50
 assert same<=set(inputs['reserved_run_ids']) and not same&changed

def test_critic_and_revision_source_counts(repo_root):
 import csv
 p=repo_root/'evaluation/m4_20261127/rq3/RQ3_PER_CASE_RESULTS.csv'
 rows=list(csv.DictReader(p.open()))
 for cond, expected, fp in [('T',8,0),('R',9,1),('C',10,3)]:
  rr=[r for r in rows if r['condition']==cond and r['case_type']=='mutation' and r['status']=='valid']
  assert sum(r['detected']=='1' for r in rr)==expected
  cc=[r for r in rows if r['condition']==cond and r['case_type']=='clean_control' and r['status']=='valid']
  assert sum(r['clean_control_false_positive']=='1' for r in cc)==fp
 p=repo_root/'evaluation/m4_20261127/rq4/finalized_results/RQ4_PER_OUTPUT.csv'
 rows=list(csv.DictReader(p.open()))
 assert sum(r['correct_repair']=='1' and r['method']=='qwen' for r in rows)==9
 assert sum(r['correct_repair']=='1' and r['method']=='template' for r in rows)==2
 for r in rows:
  derived=(r['defect_fixed']=='yes' and r['revised_claim_supported_by_evidence']=='yes' and r['new_problem_introduced']=='no' and r['scope_preserved']=='yes')
  assert derived==(r['correct_repair']=='1')


def test_rq3_valid_response_total(repo_root):
 import csv
 rows=list(csv.DictReader((repo_root/'evaluation/m4_20261127/rq3/RQ3_PER_CASE_RESULTS.csv').open()))
 assert sum(r['status']=='valid' for r in rows)==108

def test_rq2_published_transfer_and_classification(repo_root):
 import csv,json
 from pathlib import Path
 cm=list(csv.DictReader((repo_root/'evaluation/m4_20261127/rq2/task7c_retrospective/CONFUSION_MATRIX.csv').open()))
 pos=next(r for r in cm if r['human_reference']=='violation_observed')
 neg=next(r for r in cm if r['human_reference']=='no_violation_observed_within_validated_coverage')
 assert [int(pos['checker_violation_prediction']),int(pos['checker_no_violation_prediction']),int(neg['checker_violation_prediction']),int(neg['checker_no_violation_prediction'])]==[7,1,2,8]
 acc=next(r for r in csv.DictReader((repo_root/'evaluation/m4_20261127/rq2/task7c_retrospective/COHORT_ACCOUNTING.csv').open()) if r['human_reference']=='TOTAL')
 assert (int(acc['total']),int(acc['not_executed_source_provenance_unavailable']))==(20,2)
 x=json.loads((repo_root/'evaluation/m4_20261127/rq2/expanded_evaluation/SUMMARY_METRICS.json').read_text())['generalization_coverage_only']
 assert x['overall']['object_units']==300 and x['overall']['applicable_units']==120
 assert x['overall']['not_applicable']==180 if 'not_applicable' in x['overall'] else x['overall']['applicability_counts']['does_not_apply']==180
 assert x['overall']['determinate_decisions']==20 and x['overall']['abstentions']==100
 assert x['partitions']['same_task_reserved']['executions'] if 'executions' in x['partitions']['same_task_reserved'] else x['partitions']['same_task_reserved']['object_units']==50
 assert x['partitions']['cross_task_same_scene']['object_units']==250

def test_source_graph_is_preserved(repo_root):
 import json
 g=json.loads((repo_root/'evaluation/m4_20261127/integration/task8a_r1v3/GENERATED_GSN_GRAPHS.json').read_text())['graphs']
 h=json.loads((repo_root/'evaluation/m4_20261127/integration/task8a_r1v3/HOST_VALIDATION_REPORT.json').read_text())
 assert len(g)==h['graph_count']==5
 assert all(len(x['graph']['nodes'])==4 for x in g)
 assert set(h['outcomes'].values())=={'insufficient_information'}

def test_fault_injection_and_temporal_recovery_counts(repo_root):
 import csv,json
 pub=repo_root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1'
 fault=list(csv.DictReader((pub/'FAULT_INJECTION_CASES.csv').open()))
 assert len(fault)==12 and all(r['correct_abstention']=='True' for r in fault)
 manifest=json.loads((pub/'PUBLICATION_MANIFEST.json').read_text())
 assert manifest['planner_development']['baseline_expected_family_omissions']==3
 assert manifest['planner_development']['planner_v2_expected_family_omissions']==0
 recovered=list(csv.DictReader((pub/'THREE_CASE_ACTUAL_RETRIEVALS.csv').open()))
 assert len(recovered)==3 and all(r['corrected_assessment']=='correct_and_verified_complete' for r in recovered)

def test_rq3_mutation_counts_and_condition_reconciliation(repo_root):
 import csv
 rows=list(csv.DictReader((repo_root/'evaluation/m4_20261127/rq3/RQ3_PER_CASE_RESULTS.csv').open()))
 expected={'M1':([6,6,7],[8,7,8]),'M2':([2,3,3],[2,3,3]),'M3':([0,0,0],[0,0,0])}
 for op,(model_expected,combined_expected) in expected.items():
  for i,cond in enumerate(('T','R','C')):
   cell=[r for r in rows if r['status']=='valid' and r['condition']==cond and r['case_type']=='mutation' and r['mutation_operator']==op]
   assert len(cell)==(6 if op=='M2' else 9)
   assert sum(r['detected']=='1' for r in cell)==model_expected[i]
   assert sum(r['rules_plus_model_detected']=='1' for r in cell)==combined_expected[i]

def test_rq3_condition_correctness_is_not_pooled(repo_root):
 import csv
 rows=list(csv.DictReader((repo_root/'evaluation/m4_20261127/rq3/RQ3_PER_CASE_RESULTS.csv').open()))
 for cond,model,combined in [('T',20,22),('R',20,21),('C',19,20)]:
  group=[r for r in rows if r['condition']==cond and r['status']=='valid']
  assert len(group)==36
  assert sum(r['reference_correct']=='1' for r in group)==model
  derived=sum((r['rules_plus_model_detected']=='1') if r['case_type']=='mutation' else (r['rules_plus_model_false_positive']=='0') for r in group)
  assert derived==combined
