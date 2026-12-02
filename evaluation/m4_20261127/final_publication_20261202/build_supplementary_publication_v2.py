#!/usr/bin/env python3
"""Build derived, de-identified E1/E2/E3 audit tables from frozen saved reports."""
from __future__ import annotations
import argparse,csv,hashlib,json,re
from pathlib import Path
import score_e3_representation_aware_v2 as e3

def read(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def canonical_hash(x): return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def write(path,rows):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fields=list(rows[0]) if rows else []
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)

def e1_details(supp,out):
    staged=[]
    for rep in (1,2,3):
        report=read(supp/f'E1/second_critic_rep{rep}/CRITIC_REPORT_2_MODEL.json')
        for i,f in enumerate(report.get('criticisms',[]),1):
            explanation=f.get('explanation') or ''
            match=re.match(r'^Quoted statement: (.*?)\n(.*)$',explanation,re.S)
            quote=match.group(1) if match else ''
            signature=canonical_hash([f.get('category'),f.get('object_id'),f.get('node_id'),quote])
            staged.append({'finding_id':f'E1-R{rep}-F{i:02d}','repetition':rep,'category':f.get('category',''),'target_object':f.get('object_id',''),'target_node':f.get('node_id',''),'quoted_statement':quote,'cited_evidence_ids':json.dumps(f.get('evidence_ids',[]),ensure_ascii=False),'proposed_correction':f.get('suggested_action',''),'exact_signature_sha256':signature})
    bysig={}
    for r in staged:bysig.setdefault(r['exact_signature_sha256'],[]).append(r)
    for r in staged:
        dups=[x['finding_id'] for x in bysig[r['exact_signature_sha256']] if x['finding_id']!=r['finding_id']]
        r['duplicate_of']=';'.join(dups)
        r['review_status']='unlocalized finding; not a valid target detection under frozen contract; semantic concern still pending' if not r['target_object'] or not r['target_node'] else 'requires blinded human semantic judgment; no correctness label assigned'
    write(out/'E1_FINDING_DETAILS_V2.csv',staged)

def e2_details(supp,fresh,out):
    node_rows=[];edge_rows=[];object_rows=[];graph_rows=[]
    for seed in (42,43,44,45,46):
        p=(fresh/'drafter/DRAFTER_ARGUMENT.json') if seed==42 else (supp/f'E2/seed{seed}/DRAFTER_ARGUMENT.json')
        doc=read(p);bundle=doc['argument_bundle'];envhash=hashlib.sha256(p.read_bytes()).hexdigest()
        outcomes=bundle.get('execution_conclusion',{}).get('object_outcomes',{})
        backing=bundle.get('execution_conclusion',{}).get('outcome_backing',{})
        for oid,label in outcomes.items():
            b=backing.get(oid,{})
            object_rows.append({'seed':seed,'object_id':oid,'outcome':label,'outcome_citations':json.dumps(b.get('citations',[]),ensure_ascii=False),'argument_envelope_sha256':envhash,'normalized_bundle_sha256':canonical_hash(bundle)})
        for ent in bundle.get('graphs',[]):
            graph=ent.get('graph',ent);oid=ent.get('object_id') or graph.get('object_id')
            graph_rows.append({'seed':seed,'object_id':oid,'root_id':graph.get('root_id'),'graph_sha256':canonical_hash(graph),'node_count':len(graph.get('nodes',[])),'edge_count':len(graph.get('edges',[])),'argument_envelope_sha256':envhash})
            for n in graph.get('nodes',[]):
                node_rows.append({'seed':seed,'object_id':oid,'node_id':n.get('id'),'node_type':n.get('type'),'statement':n.get('statement'),'node_evidence_id':n.get('evidence_id'),'object_outcome':outcomes.get(oid,''),'outcome_citations':json.dumps(backing.get(oid,{}).get('citations',[]),ensure_ascii=False),'argument_envelope_sha256':envhash})
            for edge in graph.get('edges',[]):
                edge_rows.append({'seed':seed,'object_id':oid,'source':edge.get('source'),'target':edge.get('target'),'edge_type':edge.get('type'),'edge_sha256':canonical_hash(edge)})
    bykey={(r['seed'],r['object_id'],r['node_id']):r for r in node_rows}
    base={(r['object_id'],r['node_id']):r for r in node_rows if r['seed']==42}
    for r in node_rows:r['exact_statement_match_seed42']=r['statement']==base[(r['object_id'],r['node_id'])]['statement']
    obase={r['object_id']:r for r in object_rows if r['seed']==42}
    for r in object_rows:r['outcome_match_seed42']=r['outcome']==obase[r['object_id']]['outcome']
    ebase={(r['object_id'],r['source'],r['target'],r['edge_type']) for r in edge_rows if r['seed']==42}
    for r in edge_rows:r['edge_match_seed42']=(r['object_id'],r['source'],r['target'],r['edge_type']) in ebase
    gbase={r['object_id']:r['graph_sha256'] for r in graph_rows if r['seed']==42}
    for r in graph_rows:r['exact_graph_match_seed42']=r['graph_sha256']==gbase[r['object_id']]
    write(out/'E2_GRAPH_COMPARISON_V2.csv',graph_rows);write(out/'E2_NODE_COMPARISON_V2.csv',node_rows);write(out/'E2_OBJECT_OUTCOME_COMPARISON_V2.csv',object_rows);write(out/'E2_EDGE_COMPARISON_V2.csv',edge_rows)

def e3_examples(supp,out):
    root=supp/'E3_CASES';ledger=read(root/'FROZEN_CASE_LEDGER.json');specs={x['case_id']:x for x in ledger['cases']};rows=[]
    for case,spec in specs.items():
        for rep in (1,2,3):
            report=read(root/case/f'RESPONSE_REP{rep}.json');llm=report.get('llm',{});raw=json.loads(llm['raw_response'])['findings'];pairs=e3.accepted_raw_pairs(report,raw)
            for i,(p,accepted,status,reason) in enumerate(pairs,1):
                relevant=p.get('category') in e3.RELEVANT
                correct=e3.expected_correct(case,spec,{**p,'finding_source':'llm_proposed'}) if case!='CLEAN' else False
                target_match=bool(case!='CLEAN' and p.get('object_id')==spec.get('target_object_id') and p.get('node_id')==spec.get('target_node_id'))
                quote_match=bool(case!='CLEAN' and p.get('claim_quote')==spec.get('after'))
                cue_match=bool(case!='CLEAN' and target_match and quote_match and e3.expected_correct(case,spec,{**p,'category':next(iter(e3.UG if case.startswith('UG_') else e3.SCOPE)),'finding_source':'llm_proposed'}))
                if case=='CLEAN': scoring='off_target_excluded' if not relevant else 'clean_control_relevant_false_positive'
                elif correct and status=='accepted': scoring='accepted_true_positive'
                elif correct and status=='rejected': scoring='correct_raw_proposal_rejected_not_accepted_TP'
                elif relevant: scoring='false_positive_finding'
                else: scoring='off_target_excluded'
                rows.append({'case_id':case,'family':'clean' if case=='CLEAN' else 'unsupported_guarantee' if case.startswith('UG_') else 'scope_narrowing','repetition':rep,'proposal_index':i,'production_status':status,'rejection_reason':reason,'raw_category':p.get('category'),'raw_object_id':p.get('object_id'),'raw_node_id':p.get('node_id'),'raw_quoted_statement':p.get('claim_quote'),'expected_object_id':spec.get('target_object_id') or '', 'expected_node_id':spec.get('target_node_id') or '', 'expected_category_set':';'.join(sorted(e3.UG if case.startswith('UG_') else e3.SCOPE)) if case!='CLEAN' else '', 'expected_mutation_statement':spec.get('after') or '', 'mapped_production_category':accepted.get('category') if accepted else '', 'mapped_production_object_id':accepted.get('object_id') if accepted else '', 'mapped_production_node_id':accepted.get('node_id') if accepted else '', 'mapped_production_explanation_sha256':hashlib.sha256((accepted.get('explanation') or '').encode()).hexdigest() if accepted else '', 'accepted_finding_quote_embedding_verified':bool(accepted and accepted.get('explanation')==f"Quoted statement: {p.get('claim_quote')}\n{(p.get('explanation') or '').strip()}"), 'target_match':target_match,'expected_category_match':bool(case!='CLEAN' and p.get('category') in (e3.UG if case.startswith('UG_') else e3.SCOPE)),'exact_mutation_quote_match':quote_match,'scope_characterization_cue_match':cue_match,'frozen_score_classification':scoring})
    write(out/'E3_ERROR_EXAMPLES_V2.csv',rows)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--supplementary-root',type=Path,required=True);ap.add_argument('--fresh-root',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    e1_details(a.supplementary_root,a.out);e2_details(a.supplementary_root,a.fresh_root,a.out);e3_examples(a.supplementary_root,a.out)
if __name__=='__main__':main()
