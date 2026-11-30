from visualization.figures.render import render

def test_blocked_trajectory_is_explicit(repo_root,tmp_path):
 assert render('F07',repo_root,tmp_path)=='blocked'
 assert (tmp_path/'F07.data.json').exists()


def test_supported_figure_smoke(repo_root,tmp_path):
 assert render('F04',repo_root,tmp_path)=='generated'
 for ext in ('pdf','svg','png'):
  assert (tmp_path/f'F04.{ext}').is_file()

def test_f05_rendered_ribbon_topology_preserves_applicability(repo_root,tmp_path):
 import json
 assert render('F05',repo_root,tmp_path)=='generated'
 data=json.loads((tmp_path/'F05.data.json').read_text())
 edges=data['flow_edges']
 # Check the edges represented by the actual ribbon calls, not only cohort totals.
 assert [(e['source'],e['target'],e['count']) for e in edges]==[
  ('same','same_app',20),('same','same_na',30),
  ('changed','changed_app',100),('changed','changed_na',150),
  ('same_app','same_det',20),('changed_app','changed_abs',100)]
 assert not any(e['source'].endswith('_na') for e in edges)
 assert all(e['ribbon_width']==e['count']*.018 for e in edges)
 assert data['stage_totals']=={'cohort_to_applicability':300,'applicability_to_outcome':120}

def test_gsn_rendered_edge_mapping_matches_source(repo_root,tmp_path):
 import json
 assert render('F11',repo_root,tmp_path)=='generated'
 data=json.loads((tmp_path/'F11.data.json').read_text())
 source={(e['source'],e['target'],e['type']) for e in data['graph']['edges']}
 rendered={(e['source'],e['target'],e['type']) for e in data['rendered_edge_mappings']}
 assert rendered==source
 assert data['node_count']==4 and data['edge_count']==3

def test_generation_refuses_stale_output_dir_after_success_then_blocked_request(repo_root,tmp_path):
 import json,pytest
 from visualization.generate_all import main
 output=tmp_path/'isolated-run'
 main(['--repo-root',str(repo_root),'--output-dir',str(output),'--figure','F04'])
 manifest=output/'provenance/figure_manifest.json'
 before=manifest.read_bytes()
 assert json.loads(before)['generation_run_figures']==['F04']
 assert (output/'png/F04_retrieval_outcomes.png').is_file()
 with pytest.raises(SystemExit,match='refusing to reuse non-empty output directory'):
  main(['--repo-root',str(repo_root),'--output-dir',str(output),'--figure','F07'])
 assert manifest.read_bytes()==before
 assert not (output/'F07_controlled_fall_trajectory.data.json').exists()
 assert json.loads(manifest.read_text())['figures'][0]['outputs']

def test_revision_comparison_keeps_actual_source_statements(repo_root,tmp_path):
 import json,os,pytest
 detail=os.environ.get('RQ4_DETAIL_ROOT')
 if not detail: pytest.skip('F12 output verification requires separately authorized local RQ4 detail artifacts')
 assert render('F12',repo_root,tmp_path,detail_root=detail)=='generated'
 data=json.loads((tmp_path/'F12.data.json').read_text())
 assert data['binding_checks']['panel_edges_match_source_graph']
 assert data['panel_node_types']['template']==data['source_node_statements']['template']['U1']['type']
 for key in ('original','template','qwen'):
  assert data['source_node_statements'][key]['U1']['statement']


def test_revision_panel_node_types_follow_bound_source_graphs(repo_root,tmp_path):
 import json,os,pytest
 detail=os.environ.get('RQ4_DETAIL_ROOT')
 if not detail: pytest.skip('F12 node-type binding requires separately authorized local RQ4 detail artifacts')
 assert render('F12',repo_root,tmp_path,detail_root=detail)=='generated'
 data=json.loads((tmp_path/'F12.data.json').read_text())
 for panel,source in [('original','original'),('critic','original'),('template','template'),('qwen','qwen')]:
  assert data['panel_node_types'][panel] == data['source_node_statements'][source]['U1']['type']
