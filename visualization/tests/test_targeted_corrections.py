from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle
from visualization.figures.render import _draw_gsn_node, render


def test_gsn_standard_node_geometries_and_project_extension():
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    _draw_gsn_node(ax, 0, 0, 2, 1, 'goal', 'G1', 'claim')
    _draw_gsn_node(ax, 2.5, 0, 2, 1, 'strategy', 'S1', 'reasoning')
    _draw_gsn_node(ax, 5, 0, 2, 1, 'context', 'C1', 'context')
    _draw_gsn_node(ax, 7.5, 0, 2, 1, 'unresolved_claim', 'U1', 'open claim')
    patches = ax.patches
    assert type(patches[0]) is Rectangle  # GSN Goal
    assert isinstance(patches[1], Polygon)  # GSN Strategy
    vertices = patches[1].get_xy()[:4]
    assert len(vertices) == 4
    sides = [vertices[(i + 1) % 4] - vertices[i] for i in range(4)]
    assert abs(sides[0][0] * sides[2][1] - sides[0][1] * sides[2][0]) < 1e-9
    assert abs(sides[1][0] * sides[3][1] - sides[1][1] * sides[3][0]) < 1e-9
    assert isinstance(patches[2], FancyBboxPatch)  # rounded GSN Context
    assert isinstance(patches[3], FancyBboxPatch)  # documented project extension
    assert patches[3].get_linestyle() != patches[0].get_linestyle()
    plt.close(fig)


def test_f11_object_figures_keep_source_graphs_and_human_labels(repo_root, tmp_path):
    import json
    expected = [
        ('F11_OBJ1', 'cream_cheese_1', 'Cream cheese'),
        ('F11_OBJ2', 'ketchup_1', 'Ketchup'),
        ('F11_OBJ3', 'orange_juice_1', 'Orange juice'),
        ('F11_OBJ4', 'milk_1', 'Milk'),
        ('F11_OBJ5', 'butter_1', 'Butter'),
    ]
    for fid, source_id, label in expected:
        assert render(fid, repo_root, tmp_path) == 'generated'
        data = json.loads((tmp_path / f'{fid}.data.json').read_text())
        assert data['source_object_id'] == source_id
        assert data['protected_object_label'] == label
        edges = data['rendered_edge_mappings']
        graph_edges = {(e['source'], e['target'], e['type']) for e in data['graph']['edges']}
        assert {(e['source'], e['target'], e['type']) for e in edges} == graph_edges
        assert all(e['arrowhead_style'] == ('hollow' if e['type'] == 'in_context_of' else 'solid') for e in edges)


def test_f01_interfaces_keep_conditional_checker_admission(repo_root, tmp_path):
    import json
    assert render('F01', repo_root, tmp_path) == 'generated'
    data = json.loads((tmp_path / 'F01.data.json').read_text())
    required = {
        'recorded trajectories -> evidence repository',
        'recorded trajectories -> physical Checker',
        'approved requirements -> physical Checker',
        'approved requirements -> Drafter',
        'retrieved context -> Drafter',
        'conditionally admissible Checker assessment -> Drafter',
        'conditionally admissible Checker assessment -> Critic',
    }
    assert required <= set(data['cross_layer_dependencies'])
    assert 'No physical Checker assessment was admitted' in data['admission_limitation']
    assert 'no actionable finding -> stop' in data['revision_path']
    edges = {(edge['source'], edge['target']) for edge in data['rendered_cross_layer_connections']}
    assert ('Approved requirements', 'Drafter') in edges
    assert ('Retrieved context', 'Drafter') in edges
    assert ('Conditional Checker assessment', 'Subsequent Critic') in edges
    assert data['revision_path'].index('Revision Agent') < data['revision_path'].index('revised GSN') < data['revision_path'].index('subsequent Critic')


def test_f02_revised_argument_and_dispositions_are_explicit(repo_root, tmp_path):
    import json
    assert render('F02', repo_root, tmp_path) == 'generated'
    data = json.loads((tmp_path / 'F02.data.json').read_text())
    assert any('External human disposition' in edge for edge in data['topology'])
    assert 'Critic reviews revised argument' in data['topology'][-1][1]
    assert 'approve' in data['human_disposition'] and 'reject' in data['human_disposition'] and 'defer' in data['human_disposition']


def test_f03_historical_axis_is_bounded(repo_root, tmp_path):
    import json
    assert render('F03', repo_root, tmp_path) == 'generated'
    data = json.loads((tmp_path / 'F03.data.json').read_text())
    assert data['historical_ranking_axis'] == [0, 1]


def test_f12_parent_is_verified_and_case_is_planted(repo_root, tmp_path):
    import json, os, pytest
    detail = os.environ.get('RQ4_DETAIL_ROOT')
    if not detail:
        pytest.skip('F12 statement binding requires separately authorized local RQ4 detail artifacts')
    assert render('F12', repo_root, tmp_path, detail_root=detail) == 'generated'
    data = json.loads((tmp_path / 'F12.data.json').read_text())
    assert data['case'] == 'P2-M1c' and data['synthetic_planted_defect']
    assert data['not_observed_physical_violation']
    assert data['binding_checks']['source_parent_commit_exists']
    assert data['binding_checks']['frozen_bundle_digest_matches_public_provenance']
    assert data['binding_checks']['result_proposal_matches_exact_response']
    assert data['binding_checks']['applied_statement_matches_exact_response_edit']
    assert data['source_parent_protocol_commit'] == 'c524765604f61fbb15a5c9c7bd46d2b76516a5c3'


def test_review_document_fits_each_complete_figure_on_one_page(repo_root, tmp_path):
    from PIL import Image
    from visualization.review_document import FIGURES, build_review
    target = tmp_path / 'manuscript' / 'png'
    target.mkdir(parents=True)
    for _, stem, *_ in FIGURES:
        # Test-only neutral fixture: no empirical visual data are synthesized or plotted.
        Image.new('RGB', (1280, 720), color='white').save(target / f'{stem}.png')
    result = build_review(tmp_path, tmp_path)
    assert result['page_count'] == len(FIGURES) + 1  # one page each, plus the blocked F07 page
