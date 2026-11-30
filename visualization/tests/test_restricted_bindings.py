"""Synthetic integrity fixtures only; no empirical F07/F12 records are created here."""
import csv
import hashlib
import json
import os
from pathlib import Path

import pytest

from visualization.data_loader import validate_f07_inputs, verify_revision_response_binding


def test_f07_authorized_source_integration_inputs():
    """Validate real F07 sources only when the custodian-authorized bundle is mounted."""
    values = {
        "trajectory": os.environ.get("F07_TRAJECTORY_CSV"),
        "labels": os.environ.get("F07_APPROVED_LABELS_CSV"),
        "manifest": os.environ.get("F07_SOURCE_MANIFEST"),
        "manifest_sha256": os.environ.get("F07_SOURCE_MANIFEST_SHA256"),
    }
    if not all(values.values()):
        pytest.skip("F07 authorized source-bound measurements and approved labels are unavailable")
    validated = validate_f07_inputs(
        Path.cwd(), values["trajectory"], values["labels"], values["manifest"], values["manifest_sha256"]
    )
    assert validated["groups"] and validated["verified_artifacts"]


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write_csv(path, columns, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader();writer.writerows(rows)


def _f07_fixture(tmp_path):
    recording=tmp_path/'recording.bin';recording.write_bytes(b'test-only physical source fixture\n')
    record_sha=_sha(recording)
    obs_columns=['group_id','initialization_id','condition','object_id','frame','source_frame_id','elapsed_seconds','object_z_m','table_support','floor_contact','robot_contact','extraction_record_id','source_recording','source_recording_sha256']
    observations=[]
    for condition in ('perturbation','sham'):
        for frame in (1,2):
            observations.append({'group_id':'test-group','initialization_id':'init-test','condition':condition,'object_id':'vial_b','frame':frame,'source_frame_id':f'{condition}-frame-{frame}','elapsed_seconds':float(frame-1),'object_z_m':0.8-frame*.01,'table_support':'yes','floor_contact':'no','robot_contact':'no','extraction_record_id':f'extract-{condition}-{frame}','source_recording':'recording.bin','source_recording_sha256':record_sha})
    obs_path=tmp_path/'source_observations.csv';_write_csv(obs_path,obs_columns,observations);obs_sha=_sha(obs_path)
    label_columns=['source_record_id','group_id','initialization_id','condition','object_id','approved_outcome']
    label_source_rows=[]
    for condition,outcome in [('perturbation','support_loss'),('sham','no_support_loss')]:
        label_source_rows.append({'source_record_id':f'approved-{condition}','group_id':'test-group','initialization_id':'init-test','condition':condition,'object_id':'vial_b','approved_outcome':outcome})
    label_source=tmp_path/'approved_source.csv';_write_csv(label_source,label_columns,label_source_rows);label_sha=_sha(label_source)
    trajectory_columns=['group_id','initialization_id','condition','object_id','frame','source_frame_id','elapsed_seconds','object_z_m','table_support','floor_contact','robot_contact','source_artifact','source_sha256','extraction_record_id']
    trajectories=[]
    for row in observations:
        trajectories.append({**{k:row[k] for k in obs_columns if k not in ('source_recording','source_recording_sha256')},'source_artifact':'source_observations.csv','source_sha256':obs_sha})
    trajectory=tmp_path/'trajectory.csv';_write_csv(trajectory,trajectory_columns,trajectories)
    approved_columns=['group_id','initialization_id','condition','object_id','approved_outcome','source_artifact','source_sha256','source_record_id']
    approved=[]
    for row in label_source_rows:
        approved.append({**{k:row[k] for k in ('group_id','initialization_id','condition','object_id','approved_outcome')},'source_artifact':'approved_source.csv','source_sha256':label_sha,'source_record_id':row['source_record_id']})
    labels=tmp_path/'approved_labels.csv';_write_csv(labels,approved_columns,approved)
    bindings=[{'path':'source_observations.csv','sha256':obs_sha,'artifact_type':'trajectory_observations'},{'path':'approved_source.csv','sha256':label_sha,'artifact_type':'approved_labels'},{'path':'recording.bin','sha256':record_sha,'artifact_type':'physical_recording'}]
    manifest={'schema_version':'controlled-fall-source-binding/1','authorization_status':'approved','trajectory_csv_sha256':_sha(trajectory),'approved_labels_csv_sha256':_sha(labels),'source_artifact_bindings':bindings,'trajectory_rows':trajectories,'approved_labels':approved}
    manifest_path=tmp_path/'extraction_manifest.json';manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
    return {'trajectory':trajectory,'labels':labels,'manifest':manifest_path,'manifest_sha':_sha(manifest_path),'recording':recording,'obs':obs_path,'label_source':label_source}


def _refresh_f07_manifest(f):
    manifest=json.loads(f['manifest'].read_text())
    manifest['trajectory_csv_sha256']=_sha(f['trajectory'])
    manifest['approved_labels_csv_sha256']=_sha(f['labels'])
    manifest['trajectory_rows']=list(csv.DictReader(f['trajectory'].open()))
    manifest['approved_labels']=list(csv.DictReader(f['labels'].open()))
    f['manifest'].write_text(json.dumps(manifest,indent=2)+'\n')


def test_f07_validates_source_and_label_provenance_and_row_bindings(tmp_path):
    f=_f07_fixture(tmp_path)
    valid=validate_f07_inputs(tmp_path,f['trajectory'],f['labels'],f['manifest'],f['manifest_sha'])
    assert valid['groups']['test-group']['conditions']=={'perturbation','sham'}
    assert valid['labels_by_key'][('test-group','perturbation','vial_b')]=='support_loss'
    assert f['recording'] in valid['verified_artifacts']


def test_f07_rejects_mismatched_approved_label_source_checksum(tmp_path):
    f=_f07_fixture(tmp_path)
    rows=list(csv.DictReader(f['labels'].open()))
    rows[0]['source_sha256']='0'*64
    _write_csv(f['labels'],list(rows[0]),rows)
    manifest=json.loads(f['manifest'].read_text());manifest['approved_labels_csv_sha256']=_sha(f['labels']);manifest['approved_labels'][0]['source_sha256']='0'*64
    f['manifest'].write_text(json.dumps(manifest,indent=2)+'\n')
    with pytest.raises(ValueError,match='declared source checksum mismatch'):
        validate_f07_inputs(tmp_path,f['trajectory'],f['labels'],f['manifest'],_sha(f['manifest']))


def test_f07_rejects_inconsistent_initialization_source_binding(tmp_path):
    f=_f07_fixture(tmp_path)
    rows=list(csv.DictReader(f['trajectory'].open()));rows[0]['initialization_id']='other-init'
    _write_csv(f['trajectory'],list(rows[0]),rows)
    manifest=json.loads(f['manifest'].read_text());manifest['trajectory_csv_sha256']=_sha(f['trajectory']);manifest['trajectory_rows'][0]['initialization_id']='other-init'
    f['manifest'].write_text(json.dumps(manifest,indent=2)+'\n')
    with pytest.raises(ValueError,match='not faithfully extracted'):
        validate_f07_inputs(tmp_path,f['trajectory'],f['labels'],f['manifest'],_sha(f['manifest']))


@pytest.mark.parametrize('defect,match',[
    ('duplicate_label','duplicate approved-label binding'),
    ('duplicate_frame','duplicate trajectory binding'),
    ('condition','unsupported condition'),
    ('timestamp_order','frame order'),
    ('nonfinite','finite number'),
    ('outcome','unsupported approved physical outcome'),
])
def test_f07_rejects_invalid_identity_time_values_and_outcomes(tmp_path,defect,match):
    f=_f07_fixture(tmp_path)
    trajectories=list(csv.DictReader(f['trajectory'].open()))
    labels=list(csv.DictReader(f['labels'].open()))
    if defect=='duplicate_label': labels.append(dict(labels[0]))
    elif defect=='duplicate_frame': trajectories.append(dict(trajectories[0]))
    elif defect=='condition': trajectories[0]['condition']='control'
    elif defect=='timestamp_order': trajectories[0],trajectories[1]=trajectories[1],trajectories[0]
    elif defect=='nonfinite': trajectories[0]['object_z_m']='NaN'
    elif defect=='outcome': labels[0]['approved_outcome']='unknown_outcome'
    if defect in ('duplicate_frame','condition','timestamp_order','nonfinite'):
        _write_csv(f['trajectory'],list(trajectories[0]),trajectories)
    if defect in ('duplicate_label','outcome'):
        _write_csv(f['labels'],list(labels[0]),labels)
    _refresh_f07_manifest(f)
    with pytest.raises(ValueError,match=match):
        validate_f07_inputs(tmp_path,f['trajectory'],f['labels'],f['manifest'],_sha(f['manifest']))


def _f12_fixture(tmp_path):
    output_id='P2-M1c:Q:r1';request_sha='a'*64
    proposal={'edits':[{'op':'replace_statement','object_id':'vial_b','node_id':'U1','statement':'A source-bound test statement.','finding_ids':['CRIT-001'],'justification':'test fixture'}],'declined':[]}
    reply=json.dumps(proposal,separators=(',',':'))
    common={'run_id':output_id,'case_id':'P2-M1c','condition':'Q','repeat':1,'user_sha256':'b'*64,'system_sha256':'c'*64,'input_sha256':'d'*64}
    attempts=[{**common,'attempt':1,'reply':None,'reply_sha256':None,'error':'test-only failed attempt'},
              {**common,'attempt':2,'reply':reply,'reply_sha256':hashlib.sha256(reply.encode()).hexdigest(),'error':None}]
    response=tmp_path/'RQ4_STAGE1_RESPONSES.jsonl';response.write_text(''.join(json.dumps(x)+'\n' for x in attempts))
    statement=proposal['edits'][0]['statement']
    result={'run_id':output_id,'case_id':'P2-M1c','repeat':1,'attempts':2,'reply_sha256':attempts[1]['reply_sha256'],'revision_request_sha256':request_sha,'user_sha256':'b'*64,'system_sha256':'c'*64,'input_sha256':'d'*64,'result':{'revision_request_sha256':request_sha,'proposal':proposal,'edits':proposal['edits'],'revised_argument_bundle':{'graphs':[{'object_id':'vial_b','graph':{'nodes':[{'id':'U1','statement':statement}],'edges':[]}}]}}}
    result_path=tmp_path/'P2-M1c_Q_r1.revision_result.json';result_path.write_text(json.dumps(result,indent=2)+'\n')
    checksums=tmp_path/'ARTIFACT_SHA256SUMS.txt';checksums.write_text(f'{_sha(response)}  archived/RQ4_STAGE1_RESPONSES.jsonl 100 bytes\n{_sha(result_path)}  archived/results/qwen/{result_path.name} 100 bytes\n')
    return response,_sha(response),result_path,checksums,output_id,request_sha,{'output_id':output_id,'correct_repair':'1'},attempts


def test_f12_binds_exact_archived_response_to_evaluated_revision(tmp_path):
    f=_f12_fixture(tmp_path)
    binding=verify_revision_response_binding(*f[:7])
    assert binding['proposal_matches_archived_reply'] and binding['revised_statement_matches_archived_edit']


def test_f12_rejects_substituted_response_for_same_revision_request(tmp_path):
    response,expected_bundle_sha,result,checksums,output_id,request_sha,judgment,attempts=_f12_fixture(tmp_path)
    replacement=json.loads(attempts[1]['reply']);replacement['edits'][0]['statement']='Substituted text with the same revision request.'
    attempts[1]['reply']=json.dumps(replacement,separators=(',',':'));attempts[1]['reply_sha256']=hashlib.sha256(attempts[1]['reply'].encode()).hexdigest()
    response.write_text(''.join(json.dumps(x)+'\n' for x in attempts))
    assert json.loads(response.read_text().splitlines()[1])['run_id']==output_id
    with pytest.raises(ValueError,match='authoritative frozen response digest'):
        verify_revision_response_binding(response,expected_bundle_sha,result,checksums,output_id,request_sha,judgment)
