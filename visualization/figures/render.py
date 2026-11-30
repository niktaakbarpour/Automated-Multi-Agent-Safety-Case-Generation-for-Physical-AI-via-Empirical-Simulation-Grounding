"""Plot renderers. All empirical values trace to the publication source paths in provenance."""
from pathlib import Path
import csv,json,re,textwrap,subprocess
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon, Rectangle, PathPatch
from matplotlib.path import Path as MplPath
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
from ..style import COLORS as C
from ..common import save,sha,source_paths,git_commit
from ..data_loader import (
    load_csv_rows, load_json, validate_f07_inputs, verify_revision_response_binding, sha256_file,
    F07_TRAJECTORY_COLUMNS, F07_LABEL_COLUMNS,
)

RESULTS_SOURCE_COMMIT = "14d10980ddeef236b689370b33b0d53f4a9844f2"

def csvrows(p):
    return load_csv_rows(p)
def add_box(ax,xy,w,h,text,fc='white',ec=None,fs=8,lw=1,style='round,pad=0.02,rounding_size=0.06'):
    ec=ec or C['navy']; p=FancyBboxPatch(xy,w,h,boxstyle=style,facecolor=fc,edgecolor=ec,linewidth=lw);ax.add_patch(p);
    wrapped='\n'.join(textwrap.fill(part,max(8,int(w*9))) for part in str(text).split('\n'));ax.text(xy[0]+w/2,xy[1]+h/2,wrapped,ha='center',va='center',fontsize=fs,color=C['dark']);return p
def arrow(ax,a,b,color=None,ls='-',lw=1.2,rad=0,zorder=3):
    ann=ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='->',color=color or C['navy'],lw=lw,linestyle=ls,connectionstyle=f'arc3,rad={rad}'))
    ann.set_zorder(zorder)

def ribbon(ax, start, end, width, color, alpha=.72, curvature=.38, label=None):
    """Draw a smooth alluvial band; width is proportional to count in data units."""
    x0,y0=start; x1,y1=end; dx=x1-x0; c=curvature*dx
    verts=[(x0,y0+width/2),(x0+c,y0+width/2),(x1-c,y1+width/2),(x1,y1+width/2),
           (x1,y1-width/2),(x1-c,y1-width/2),(x0+c,y0-width/2),(x0,y0-width/2),(x0,y0+width/2)]
    codes=[MplPath.MOVETO,MplPath.CURVE4,MplPath.CURVE4,MplPath.CURVE4,MplPath.LINETO,MplPath.CURVE4,MplPath.CURVE4,MplPath.CURVE4,MplPath.CLOSEPOLY]
    patch=PathPatch(MplPath(verts,codes),facecolor=color,edgecolor='white',lw=.45,alpha=alpha,zorder=1)
    ax.add_patch(patch)
    if label: ax.text((x0+x1)/2,(y0+y1)/2,label,ha='center',va='center',fontsize=7.8,color=C['dark'],zorder=3)
    return patch

def _draw_gsn_node(ax, x, y, w, h, typ, nid, statement, fs=8, highlight=None):
    """Render a GSN node with conventional geometry and preserved source identity."""
    t=str(typ).lower(); edge=highlight or C['navy']; fc='white'
    if highlight==C['orange']: fc=C['pale_orange']
    elif highlight==C['teal']: fc=C['pale_green']
    if 'goal' in t or t in ('g','goalnode'):
        patch=Rectangle((x,y),w,h,fc=fc,ec=edge,lw=1.15)
    elif 'strategy' in t or t in ('s','strategynode'):
        # Standard GSN Strategy: a true parallelogram with four vertices.
        inset=.16*w
        patch=Polygon([(x+inset,y+h),(x+w,y+h),(x+w-inset,y),(x,y)],closed=True,fc=fc,ec=edge,lw=1.15)
    elif 'context' in t or t in ('c','contextnode'):
        patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.025,rounding_size=.10',fc=fc,ec=edge,lw=1.1)
    elif 'assumption' in t or t in ('a','assumptionnode'):
        patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.025,rounding_size=.10',fc=fc,ec=edge,lw=1.1,linestyle='--')
    elif 'justification' in t or t in ('j','justificationnode'):
        patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.025,rounding_size=.10',fc=fc,ec=edge,lw=1.1,linestyle=':')
    elif 'solution' in t or t in ('sn','solutionnode'):
        patch=Rectangle((x,y),w,h,fc=fc,ec=edge,lw=1.1)
        ax.plot([x+.08*w,x+w-.08*w],[y+.12*h,y+.12*h],color=edge,lw=.7,zorder=2)
    else: # unresolved_claim is project-specific; retain it as an explicit extension.
        patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.025,rounding_size=.06',fc=C['pale_orange'] if highlight!=C['teal'] else C['pale_green'],ec=edge,lw=1.2,linestyle=(0,(3,2)))
    ax.add_patch(patch)
    title=f'{typ.replace("_", " ")} · {str(nid).split(":")[-1]}'
    if not statement:
        ax.text(x+w/2,y+h*.52,str(nid).split(':')[-1],ha='center',va='center',fontsize=max(5.5,fs*.78),weight='bold',color=C['navy'])
    else:
        title_y=.69 if ('strategy' in t or t in ('s','strategynode')) else .84
        ax.text(x+w/2,y+h*title_y,title,ha='center',va='center',fontsize=max(6.2,fs*.82),weight='bold',color=C['navy'])
        ax.text(x+w/2,y+h*.36,statement,ha='center',va='center',fontsize=fs,wrap=True,color=C['dark'],linespacing=1.05)
    return patch
def render(fid,root,out,pres=False,detail_root=None,trajectory_csv=None,labels_csv=None,
           extraction_manifest=None,extraction_manifest_sha256=None):
    root=Path(root);out=Path(out); src=source_paths(root); files=[]; data={}; status='generated'
    def f(key,name):
        p=root/src[key]/name if key in src and Path(src[key]).suffix=='' else root/src[key] if key in src else root/name
        files.append(p);return p
    if fid=='F01':
        files.extend([root/'drafter/README.md',root/'drafter/revision/README.md',root/'critic/README.md',root/'evaluation/m4_20261127/integration/task8a_r1v3/TASK8A_CPU_READINESS_PUBLIC.md']);fig,axs=plt.subplots(1,1,figsize=(8.4,4.7) if pres else (7.3,4.2)); axs=np.atleast_1d(axs)
        def panel(ax,mode):
            ax.set(xlim=(0,12),ylim=(0,10));ax.axis('off');
            if mode=='A':
                cols=[(0.4,8.0,11.2,1.5,'PHYSICAL EXECUTION & REQUIREMENTS',C['lightblue']),(0.4,5.25,11.2,1.55,'EVIDENCE PROCESSING & ADMISSION',C['pale_green']),(0.4,1.0,11.2,3.05,'ARGUMENT GENERATION & REVISION',C['pale_purple'])]
                for x,y,w,h,t,fc in cols:ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.025,rounding_size=.11',fc=fc,ec='none'));ax.text(x+.16,y+h-.10,t,ha='left',va='top',fontsize=8.2,weight='bold',color=C['navy'])
                boxes={'Policy & simulator':(.7,8.05,1.65,.72),'Recorded trajectories':(2.7,8.05,1.72,.72),'Task & scene':(4.75,8.05,1.45,.72),'Requirements Generator':(6.55,8.05,1.78,.72),'Approved requirements':(8.65,8.05,1.8,.72),'Evidence repository':(.75,5.38,1.75,.72),'Retriever':(3.0,5.38,1.48,.72),'Physical Checker':(5.05,5.38,1.68,.72),'Admission gate':(7.35,5.38,1.55,.72),'Conditional assessment':(9.52,5.38,1.7,.72),'Drafter':(.75,2.35,1.5,.82),'GSN argument':(2.75,2.35,1.5,.82),'Critic 1':(4.72,2.35,1.35,.82),'Human approval':(6.52,2.35,1.5,.82),'Revision Agent':(8.50,2.35,1.5,.82),'Critic 2\n(revised GSN)':(10.32,2.35,1.25,.82)}
                for name,(x,y,w,h) in boxes.items():
                    fc=C['white']; ec=C['navy'];
                    if name in ('Physical Checker','Revision Agent','Critic 2\n(revised GSN)'):ec=C['purple'] if name=='Revision Agent' else C['orange'];
                    add_box(ax,(x,y),w,h,name,fc=fc,ec=ec,fs=8.2 if not pres else 9.5,lw=1.1)
                def conn(a,b,ls='-',color=None,rad=0):
                    x,y,w,h=boxes[a];u,v,ww,hh=boxes[b];arrow(ax,(x+w,y+h/2),(u,v+hh/2),color=color or C['navy'],ls=ls,lw=1.15,rad=rad)
                def routed(points, color, ls='-', lw=1.05):
                    """Draw a directed orthogonal interface through whitespace."""
                    for p0,p1 in zip(points[:-2],points[1:-1]):
                        ax.plot([p0[0],p1[0]],[p0[1],p1[1]],color=color,lw=lw,ls=ls,zorder=4,solid_capstyle='round')
                    arrow(ax,points[-2],points[-1],color=color,ls=ls,lw=lw,zorder=2.5)
                for a,b in [('Policy & simulator','Recorded trajectories'),('Task & scene','Requirements Generator'),('Requirements Generator','Approved requirements'),('Evidence repository','Retriever'),('Physical Checker','Admission gate'),('Admission gate','Conditional assessment'),('Drafter','GSN argument'),('GSN argument','Critic 1'),('Critic 1','Human approval'),('Human approval','Revision Agent'),('Revision Agent','Critic 2\n(revised GSN)')]:conn(a,b,ls='--' if a in ('Physical Checker','Admission gate','Revision Agent','Critic 2\n(revised GSN)') else '-')
                # Inter-layer dependencies are real directed connectors, routed around nodes.
                # The lines use whitespace lanes and terminate at component boundaries.
                routed([(3.56,8.05),(3.56,6.43),(1.63,6.43),(1.63,6.10)],C['blue'],'-',.95)  # trajectory -> repository
                routed([(4.28,8.05),(4.28,6.72),(5.35,6.72),(5.35,6.10)],C['blue'],'-',.95)  # trajectory -> Checker
                routed([(9.58,8.05),(9.58,6.96),(6.40,6.96),(6.40,6.10)],C['purple'],'-',.95)  # requirement -> Checker
                routed([(10.28,8.05),(11.80,8.05),(11.80,4.35),(.45,4.35),(.45,2.96),(.75,2.96)],C['purple'],'-',.95)  # requirement -> Drafter
                routed([(3.74,5.38),(3.74,4.68),(1.50,4.68),(1.50,3.17)],C['blue'],':',1.2)  # retrieved context -> Drafter
                routed([(10.37,5.38),(10.37,3.43),(10.895,3.43),(10.895,3.17)],C['teal'],'--',1.0)  # conditional assessment -> subsequent Critic
                routed([(10.78,5.38),(10.78,4.95),(.60,4.95),(.60,2.58),(.75,2.58)],C['teal'],'--',.95)  # conditional assessment -> Drafter
                ax.text(.75,1.78,'No actionable finding → stop',ha='left',fontsize=6.1,color=C['teal'],weight='bold')
                ax.text(6.05,1.78,'Approved finding → revise → Critic rechecks revised GSN',ha='left',fontsize=6.1,color=C['orange'],weight='bold')
            else:
                ax.text(.4,9.45,'LEFT-TO-RIGHT MODULAR VIEW',fontsize=8.2,weight='bold',color=C['navy'])
                groups=[(0.35,1.0,2.45,7.8,'EXECUTION & REQUIREMENT',C['lightblue']),(3.15,1.0,2.45,7.8,'EMPIRICAL EVIDENCE',C['pale_green']),(5.95,1.0,2.45,7.8,'ARGUMENT REASONING',C['pale_purple']),(8.75,1.0,2.75,7.8,'REVIEW & REFINEMENT','#F5F1E8')]
                for x,y,w,h,t,fc in groups:ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.025,rounding_size=.12',fc=fc,ec='none'));ax.text(x+w/2,8.35,t,ha='center',fontsize=7.8,weight='bold',color=C['navy'])
                b={'Policy + simulator':(.67,6.45,1.8,.78),'Recorded trajectory':(.67,4.95,1.8,.78),'Task / scene':(.67,3.45,1.8,.78),'Requirements Generator\n+ researcher approval':(.67,1.75,1.8,.88),'Evidence repository':(3.45,6.35,1.85,.82),'Retrieval':(3.45,4.8,1.85,.82),'Physical Checker':(3.45,3.25,1.85,.82),'Admissible Checker\nassessment*':(3.45,1.7,1.85,.82),'Drafter':(6.25,6.15,1.85,.88),'Generated GSN':(6.25,4.55,1.85,.88),'Critic':(6.25,2.95,1.85,.88),'Actionable finding?':(9.15,6.15,1.95,.88),'Human approval':(9.15,4.55,1.95,.88),'Revision Agent':(9.15,2.95,1.95,.88),'Critic on revised GSN':(9.15,1.45,1.95,.78)}
                for n,(x,y,w,h) in b.items():add_box(ax,(x,y),w,h,n,fc='white',fs=8.2 if not pres else 9.5)
                pairs=[('Policy + simulator','Recorded trajectory'),('Task / scene','Requirements Generator\n+ researcher approval'),('Recorded trajectory','Evidence repository'),('Evidence repository','Retrieval'),('Recorded trajectory','Physical Checker'),('Physical Checker','Admissible Checker\nassessment*'),('Drafter','Generated GSN'),('Generated GSN','Critic'),('Critic','Actionable finding?'),('Actionable finding?','Human approval'),('Human approval','Revision Agent'),('Revision Agent','Critic on revised GSN')]
                for a,bn in pairs:
                    x,y,w,h=b[a];u,v,ww,hh=b[bn]; color=C['orange'] if a in ('Physical Checker','Revision Agent') else C['navy'];ls='--' if a in ('Physical Checker','Revision Agent') else '-'
                    if abs(u-x)<.1:arrow(ax,(x+w/2,y),(u+ww/2,v+hh),color=color,ls=ls)
                    elif u>x:arrow(ax,(x+w,y+h/2),(u,v+hh/2),color=color,ls=ls,rad=.08 if v<y else -.08)
                    else:arrow(ax,(x+w/2,y),(u+ww/2,v+hh),color=color,ls=ls)
                # Cross-layer interfaces are registered in the whitespace between rows;
                # connector semantics are explicit without crossing component nodes.
                ax.text(4.3,2.78,'Trajectory → repository + Checker',ha='center',fontsize=6.1,color=C['blue'])
                ax.text(4.3,2.56,'Approved requirement → Checker + Drafter',ha='center',fontsize=6.1,color=C['purple'])
                ax.text(4.3,2.34,'Retrieved context → Drafter (context only)',ha='center',fontsize=6.1,color=C['blue'])
                ax.text(4.3,2.12,'Conditional admitted assessment → Drafter + Critic*',ha='center',fontsize=6.1,color=C['teal'])
                # Give the decision a clean stop leg; the dotted/dashed input routes are represented in the legend.
                arrow(ax,(11.1,6.2),(11.1,5.5),color=C['teal']);ax.text(11.1,5.35,'No: stop',ha='center',fontsize=7.4,color=C['teal'])
                ax.text(10.0,1.0,'* No Checker assessment admitted in the accepted run.',ha='center',fontsize=6.8,color=C['orange'])
            ax.text(6.0,.60,'Solid: validated software pathway  ·  Dashed: proposed or empirically unvalidated',ha='center',fontsize=6.5,color=C['dark'])
            ax.text(6.0,.28,'Dotted blue: retrieved context is not automatically admissible evidence',ha='center',fontsize=6.5,color=C['dark'])
        panel(axs[0],'A');axs[0].set_title('Layered architecture',loc='left',weight='bold',pad=4)
        fig.subplots_adjust(left=.035,right=.985,top=.92,bottom=.075)
        data={'alternatives':['A layered architecture','B left-to-right modular framework'],'selected_primary':'A layered architecture with direct routed inter-layer connections; both existing alternatives inspected and the layered layout selected for clarity','pathway_legend':{'solid':'implemented software pathway','dashed':'proposed or empirically unvalidated integration','dotted blue':'retrieved context remains contextual and does not imply evidence admission'},'cross_layer_dependencies':['recorded trajectories -> evidence repository','recorded trajectories -> physical Checker','approved requirements -> physical Checker','approved requirements -> Drafter','retrieved context -> Drafter','conditionally admissible Checker assessment -> Drafter','conditionally admissible Checker assessment -> Critic'],'rendered_cross_layer_connections':[{'source':'Recorded trajectories','target':'Evidence repository','direction':'source to target','style':'solid blue'},{'source':'Recorded trajectories','target':'Physical Checker','direction':'source to target','style':'solid blue'},{'source':'Approved requirements','target':'Physical Checker','direction':'source to target','style':'solid purple'},{'source':'Approved requirements','target':'Drafter','direction':'source to target','style':'solid purple'},{'source':'Retrieved context','target':'Drafter','direction':'source to target','style':'dotted blue'},{'source':'Conditional Checker assessment','target':'Drafter','direction':'source to target','style':'dashed teal; conditional; not empirically admitted'},{'source':'Conditional Checker assessment','target':'Subsequent Critic','direction':'source to target','style':'dashed teal; conditional; not empirically admitted'}],'admission_limitation':'No physical Checker assessment was admitted in the accepted integrated run; conditional interfaces do not assert successful admission.','revision_path':'Critic finding -> human approval -> Revision Agent -> revised GSN -> subsequent Critic; no actionable finding -> stop.','claim':'No physical safety established. The integrated physical evidence-admission route is not empirically demonstrated.'}
    elif fid=='F02':
        files.extend([root/'critic/README.md',root/'critic/critic.py',root/'critic/checks.py',root/'critic/assessments.py',root/'critic/llm.py',root/'critic/r1v3.py'])
        fig,ax=plt.subplots(figsize=(8.4 if pres else 7.3,4.25 if pres else 3.9));ax.set(xlim=(0,10),ylim=(0,5.4));ax.axis('off')
        ax.text(.15,5.13,'IMPLEMENTED CRITIC REVIEW PATH',fontsize=8.4,weight='bold',color=C['navy'])
        # Upper row: deterministic validation and admission; admission affects context only.
        upper=[('Argument + evidence',(.25,3.95,1.45,.62)),('Input / scope\nvalidation',(2.0,3.95,1.45,.62)),('Deterministic\nchecks',(3.8,3.95,1.45,.62)),('Evidence\nadmission',(5.6,3.95,1.35,.62)),('Model-visible\ncontext',(7.3,3.95,1.35,.62)),('LLM\ncritique',(8.95,3.95,.9,.62))]
        for label,(x,y,w,h) in upper:add_box(ax,(x,y),w,h,label,fc='white',fs=7.5 if not pres else 8.5)
        for i in range(len(upper)-1):
            x,y,w,h=upper[i][1];u,v,ww,hh=upper[i+1][1];arrow(ax,(x+w,y+h/2),(u,v+hh/2),lw=.95)
        # Invalid input is a distinct early rejection; missing Checker admission is not a stop.
        ax.add_patch(FancyBboxPatch((2.0,2.9),1.45,.55,boxstyle='round,pad=.02',fc=C['pale_orange'],ec=C['orange'],lw=.8));ax.text(2.725,3.175,'Invalid input\nreject; no model call',ha='center',va='center',fontsize=7.2,color=C['dark'])
        arrow(ax,(2.72,3.95),(2.72,3.47),color=C['orange'],ls='--',lw=.9)
        ax.text(6.3,3.65,'No admitted Checker verdict does not stop logical critique.',ha='center',fontsize=7.0,color=C['blue'])
        # Lower row runs right-to-left to keep the Critic-to-validation edge short.
        lower=[('Finding\nvalidation',(8.0,1.55,1.5,.67)),('Actionable?',(6.0,1.47,1.05,.82)),('External human\ndisposition',(4.1,1.55,1.4,.67)),('Revision of\napproved finding',(2.15,1.55,1.45,.67)),('Critic reviews\nrevised argument',(.25,1.55,1.3,.67))]
        for label,(x,y,w,h) in lower:
            if label=='Actionable?':
                ax.add_patch(Polygon([(x+w/2,y+h),(x+w,y+h/2),(x+w/2,y),(x,y+h/2)],closed=True,fc='white',ec=C['navy'],lw=.9));ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=7.2,weight='bold')
            else:add_box(ax,(x,y),w,h,label,fc='white',fs=7.5 if not pres else 8.5)
        arrow(ax,(9.4,3.95),(8.75,2.22),rad=.08,lw=.95)
        ax.text(9.2,2.82,'accepted / screened',fontsize=6.2,ha='center',color=C['teal'],bbox={'fc':'white','ec':'none','pad':.5})
        arrow(ax,(8.45,1.55),(8.275,.92),color=C['orange'],ls='--',lw=.85);
        arrow(ax,(8.95,1.55),(9.425,.92),color=C['gray'],ls=':',lw=.85)
        arrow(ax,(8.0,1.88),(7.05,1.88),lw=.9)
        arrow(ax,(6.0,1.88),(5.5,1.88),color=C['teal'],lw=.9);ax.text(5.76,2.02,'Yes',fontsize=7,color=C['teal'],ha='center')
        arrow(ax,(6.52,1.47),(6.52,.9),color=C['gray'],lw=.9);ax.text(6.7,.68,'No: stop',fontsize=6.1,color=C['dark'],va='center',ha='center')
        arrow(ax,(4.1,1.88),(3.6,1.88),color=C['teal'],lw=.9);ax.text(3.85,2.02,'approve',fontsize=6.4,color=C['teal'],ha='center')
        arrow(ax,(4.52,1.55),(4.1,.99),color=C['orange'],ls='--',lw=.8);ax.text(3.6,.68,'Human reject',fontsize=6.0,color=C['orange'],ha='center')
        arrow(ax,(5.08,1.55),(5.48,.99),color=C['gray'],ls=':',lw=.8);ax.text(5.3,.68,'Human defer',fontsize=6.0,color=C['dark'],ha='center')
        add_box(ax,(7.65,.42),1.25,.50,'Critic\nrejects',fc=C['pale_orange'],ec=C['orange'],fs=6.2,lw=.7,style='round,pad=.01,rounding_size=.03')
        add_box(ax,(9.0,.42),.85,.50,'Critic\ndefers',fc=C['white'],ec=C['gray'],fs=6.0,lw=.7,style='round,pad=.01,rounding_size=.03')
        arrow(ax,(2.15,1.88),(1.55,1.88),color=C['orange'],ls='--',lw=.9)
        # Explicit terminal categories preserve rejection semantics without adding unsupported processing stages.
        ax.text(.25,.30,'Logical or missing-evidence objections can be reviewed without an admitted physical verdict.',fontsize=6.0,color=C['dark'])
        ax.text(.25,.10,'Human disposition is external; the subsequent Critic receives the revised argument.',fontsize=6.0,color=C['orange'])
        fig.subplots_adjust(left=.025,right=.99,top=.97,bottom=.08)
        data={'workflow':'Implemented Critic deterministic checks precede model reasoning after input validation. Evidence admission affects Checker evidence context but does not stop logical or missing-evidence criticism.','implementation_sources':['critic/critic.py','critic/r1v3.py','critic/checks.py','critic/llm.py'],'accepted_classes':['logical objection','missing-evidence objection'],'rejected_classes':['invalid input','unsupported empirical objection','malformed, duplicate, out-of-scope finding'],'deferred_class':'unresolved C09 objection retained as an unresolved concern, not established as fact','human_disposition':'External to the Critic implementation: approve actionable finding for revision, reject it, or defer it as unresolved.','revised_argument_path':'Revision output is a revised GSN argument supplied to the subsequent Critic interface.','topology':[['Argument + evidence','Input / scope validation'],['Input / scope validation','Deterministic checks'],['Deterministic checks','Evidence admission'],['Evidence admission','Model-visible context'],['Model-visible context','LLM critique'],['LLM critique','Finding validation'],['Finding validation','Actionable?'],['Actionable?','External human disposition'],['External human disposition','Revision of approved finding'],['Revision of approved finding','Critic reviews revised argument']]}
    elif fid=='F03':
        report=f('ablations',''); txt=report.read_text()
        # Historical source comparison and finalized family-level tables parsed from the source markdown.
        hist=root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/HISTORICAL_5J_COMPARISON.md';files.extend([hist,root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/RETRIEVAL_METRICS.md']); ht=hist.read_text()
        # Use finalized family-level exact/lexical/semantic rows, all 136 and common-channel 72.
        modes=['exact','lexical','semantic','field_single','hybrid_single','bundle'];
        def table(text, marker):
            section=text[text.index(marker):]; rows={}
            for line in section.splitlines():
                if len(rows)>=6: break
                m=re.match(r'\|\s*(\w+)\s*\|\s*(\d+)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*([0-9/]+)\s*\|',line)
                if m:rows[m.group(1)]=[float(m.group(i)) for i in range(3,7)]+[m.group(7)]
            return rows
        full=table(txt,'All eligible V2 obligations'); common=table(txt,'V2 on the common channel-only subset')
        # Historical ranking comparison is independently tabulated in its report.
        hrows=[]
        for line in ht.splitlines():
            m=re.match(r'\|\s*(exact|semantic|lexical)\s*\|\s*96\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|',line)
            if m:hrows.append((m.group(1),[float(m.group(i)) for i in range(2,6)]))
        names=['P@1','R@5','R@20','MRR']; fig=plt.figure(figsize=(7.3,6.4));gs=fig.add_gridspec(3,1,height_ratios=[.75,1.15,1.15],hspace=.48);ax=fig.add_subplot(gs[0,0]);
        metric_labels=['Precision@1','Recall@20','Mean reciprocal rank'];method_colors={'exact':C['blue'],'lexical':C['orange'],'semantic':C['purple']};method_markers={'exact':'o','lexical':'s','semantic':'D'};method_labels={'exact':'Exact','lexical':'Lexical','semantic':'Semantic'}
        vals_by={name:vals for name,vals in hrows}
        for j,(metric,label) in enumerate([(0,metric_labels[0]),(2,metric_labels[1]),(3,metric_labels[2])]):
            for i,method in enumerate(['exact','lexical','semantic']):
                v=vals_by[method][metric]; yy=2-j+(i-1)*.22;ax.scatter(v,yy,s=36,marker=method_markers[method],color=method_colors[method],zorder=3,edgecolor='white',linewidth=.55,clip_on=False);ha='right' if v>=.72 else 'left';tx=v-.015 if ha=='right' else v+.015;ax.text(tx,yy,f'{method_labels[method]} {v:.3f}',fontsize=7.2,va='center',ha=ha,clip_on=False)
        ax.set_yticks([2,1,0],metric_labels);ax.set_xlim(0,1.0);ax.set_ylim(-.48,2.48);ax.set_xlabel('Ranking score (0–1)');ax.set_title('(a) Historical relevance ranking · 96 queries per method',loc='left',weight='bold',fontsize=9.2);ax.grid(axis='x',color=C['grid'],lw=.55);ax.tick_params(axis='both',labelsize=8)
        human_modes=['Exact selector','Lexical','Semantic','Field / single source','Hybrid / single source','Multi-source bundle']
        im=None
        for idx,(label,rows) in enumerate([('FULL EVALUATION · n=136',full),('COMMON-CHANNEL SUBSET · n=72',common)]):
            a=fig.add_subplot(gs[idx+1,0]); mat=np.array([[rows[m][k] for k in range(4)] for m in modes]);im=a.imshow(mat,vmin=0,vmax=1,cmap='Blues',aspect='auto')
            for i in range(len(modes)):
                for j in range(4):a.text(j,i,f'{mat[i,j]:.2f}',ha='center',va='center',fontsize=7.3,color='white' if mat[i,j]>.64 else C['dark'],weight='normal')
            a.set_yticks(range(6),human_modes);a.set_xticks(range(4),['P@1','R@5','R@20','MRR']);a.set_title(f'({"b" if idx==0 else "c"}) {label}',loc='left',weight='bold',fontsize=8.3,pad=4);a.tick_params(axis='y',labelsize=7.6);a.tick_params(axis='x',labelsize=7.6);a.set_xticks(np.arange(-.5,4,1),minor=True);a.set_yticks(np.arange(-.5,6,1),minor=True);a.grid(which='minor',color='white',linewidth=1.2);a.tick_params(which='minor',bottom=False,left=False);a.set_xlim(-.5,3.5)
        cb=fig.colorbar(im,ax=fig.axes[1:],fraction=.025,pad=.015,label='Score (shared 0–1 scale)');cb.ax.tick_params(labelsize=7)
        fig.subplots_adjust(left=.32,right=.86,top=.965,bottom=.07,hspace=.48)
        cb.ax.set_position([.89,.13,.018,.38])
        data={'historical_relevance':hrows,'historical_ranking_axis':[0,1],'full_n136':full,'common_n72':common,'family_methods':human_modes,'heatmap_common_scale':[0,1],'note':'Exact method receives structured selectors; retrieval methods differ in endpoint coverage. Relevance does not establish physical evidence sufficiency.'}
    elif fid=='F04':
        p=f('rq1','CASE_ASSESSMENTS.csv'); rows=csvrows(p);files.extend([root/src['rq1']/'PUBLICATION_MANIFEST.json',root/src['rq1']/'RQ1_FINAL_RESULTS.md']); counts={'Verified complete':sum(r['final_assessment']=='correct_and_verified_complete' for r in rows),'Correct abstention':sum(r['final_assessment']=='correct_abstention' for r in rows),'Evaluation unavailable':sum(r['final_assessment']=='evaluation_unavailable' for r in rows)}
        assert sum(counts.values())==216,counts
        fault=csvrows(f('rq1','FAULT_INJECTION_CASES.csv'));fault_types={k:sum(r['fault_condition']==k for r in fault) for k in ['missing_source','corrupt_source','symlink_source','replace_source']};assert len(fault)==12 and all(v==3 for v in fault_types.values()) and all(r['correct_abstention']=='True' for r in fault);data={'normal_replay':counts,'fault_injection':{'correct_rejections':len(fault),'by_type':fault_types},'confirmed_false_complete':0}
        fig,(a,b)=plt.subplots(2,1,figsize=(7.2,3.55),gridspec_kw={'height_ratios':[1.75,1.05]}); colors=[C['teal'],C['blue'],C['gray']]; labels=list(counts); starts=[0]
        for i,(lab,n) in enumerate(counts.items()):
            for k in range(n):
                idx=starts[-1]+k;x=idx%24;y=8-idx//24;a.add_patch(Rectangle((x,y),.9,.9,facecolor=colors[i],edgecolor='white',lw=.35))
            starts.append(starts[-1]+n)
        a.set(xlim=(0,24),ylim=(-.1,10.45));a.axis('off');a.text(0,10.4,'(a) Corrected normal replay · 216 exact query cells',weight='bold',fontsize=7.7)
        for i,(lab,n) in enumerate(counts.items()):
            xpos=[.2,8.0,16.0][i];a.add_patch(Rectangle((xpos,9.52),.3,.3,fc=colors[i],ec='white',lw=.35));a.text(xpos+.42,9.67,f'{["Complete","Correct abstention","Unavailable"][i]}: {n} ({n/216:.1%})',fontsize=6.5,color=C['dark'],ha='left',va='center',weight='bold')
        # Row-per-fault, three trials per row. Every tile represents one fault injection.
        fault_labels=['Missing source','Corrupted source','Symbolic-link substitution','Source replacement'];b.axis('off');b.set(xlim=(0,7.2),ylim=(-.15,4.7));b.text(0,4.58,'(b) Supplemental source-integrity faults · 12 separate tests',weight='bold',fontsize=8.6)
        for i,label in enumerate(fault_labels):
            y=3.65-i*.91;b.text(0,y+.26,label,ha='left',va='center',fontsize=7.6)
            for j in range(3):
                x=3.25+j*.78;b.add_patch(Rectangle((x,y),.62,.52,fc=C['pale_green'],ec=C['teal'],lw=.8));b.text(x+.31,y+.26,'✓',ha='center',va='center',color=C['teal'],fontsize=9,weight='bold')
            b.text(5.85,y+.26,'3/3 rejected',ha='left',va='center',fontsize=7.5,color=C['teal'],weight='bold')
        data['fault_types']=4
    elif fid in ('F05','F06','F06_combined'):
        files.extend([root/'evaluation/m4_20261127/rq2/expanded_evaluation/SUMMARY_METRICS.json',root/'evaluation/m4_20261127/rq2/expanded_evaluation/METHODS_AND_LIMITATIONS.md']);transfer=json.loads((root/'evaluation/m4_20261127/rq2/expanded_evaluation/SUMMARY_METRICS.json').read_text()); part=transfer['generalization_coverage_only']['partitions']; overall=transfer['generalization_coverage_only']['overall'];
        if fid=='F05':
            # Bind execution denominators independently from the frozen run IDs and
            # prediction rows; the summary table alone only counts object assessments.
            transfer_root=root/'evaluation/r1_v3_generalization'; inputs=json.loads((transfer_root/'INPUTS.json').read_text()); predictions=json.loads((transfer_root/'execution/predictions.json').read_text()); files.extend([transfer_root/'FINAL_VERIFICATION.md',transfer_root/'INPUTS.json',transfer_root/'execution/predictions.json'])
            reserved=set(inputs['reserved_run_ids']); same_runs={r['run_id'] for r in predictions if r['partition']=='same_task_reserved'}; changed_runs={r['run_id'] for r in predictions if r['partition']=='cross_task_same_scene'}
            if len(predictions)!=300 or len(same_runs)!=10 or len(changed_runs)!=50 or same_runs & changed_runs or not same_runs <= reserved: raise ValueError('Published transfer execution partition does not reconcile to 10 reserved and 50 changed-task runs')
            for key,expected in [('same_task_reserved',(50,20,30,20,0)),('cross_task_same_scene',(250,100,150,0,100))]:
                s=part[key]; actual=(s['object_units'],s['applicability_counts']['applies'],s['applicability_counts']['does_not_apply'],s['determinate_decisions'],s['abstentions'])
                if actual!=expected or actual[1]+actual[2]!=actual[0] or actual[1]!=actual[3]+actual[4]: raise ValueError(f'Transfer flow does not conserve {key}: {actual}')
            if (overall['object_units'],overall['applicability_counts']['applies'],overall['applicability_counts']['does_not_apply'],overall['determinate_decisions'],overall['abstentions'])!=(300,120,180,20,100): raise ValueError('Overall transfer totals changed')
            width=10.0 if pres else 7.3;height=5.8 if pres else 4.8
            fig,ax=plt.subplots(figsize=(width,height));ax.set(xlim=(0,12),ylim=(0,10));ax.axis('off')
            same=part['same_task_reserved'];changed=part['cross_task_same_scene'];scale=.018
            centers={'same':7.75,'changed':3.85};flow_nodes={};drawn_flows=[]
            # Stages are separate columns. Each ribbon's count controls its thickness.
            x0,x1,x2=1.8,5.35,9.0;barw=.20
            ax.text(x0,9.2,'TASK COHORT',ha='center',fontsize=8.1,weight='bold',color=C['navy'])
            ax.text(x1,9.2,'REQUIREMENT APPLICABILITY',ha='center',fontsize=8.1,weight='bold',color=C['navy'])
            ax.text(x2,9.2,'APPLICABLE OUTCOME',ha='center',fontsize=8.1,weight='bold',color=C['navy'])
            def flow(source,target,count,start,end,color):
                if count<=0:return
                ribbon(ax,start,end,count*scale,color,alpha=.63 if color==C['gray'] else .72,curvature=.32)
                drawn_flows.append({'source':source,'target':target,'count':count,'start':list(start),'end':list(end),'ribbon_width':count*scale})
            for cohort,stats in [('same',same),('changed',changed)]:
                app=stats['applicability_counts']['applies'];na=stats['applicability_counts']['does_not_apply'];total=stats['object_units'];cy=centers[cohort];total_h=total*scale
                app_c=cy+na*scale/2;na_c=cy-app*scale/2
                cohort_color=C['blue'] if cohort=='same' else C['purple']
                # Cohort source is subdivided into proportional applicability bands.
                ax.add_patch(Rectangle((x0-barw/2,cy-total_h/2),barw,total_h,fc=C['navy'] if cohort=='same' else C['purple'],ec='white',lw=.7,zorder=3))
                ax.add_patch(Rectangle((x1-barw/2,app_c-app*scale/2),barw,app*scale,fc=cohort_color,ec='white',lw=.7,zorder=3))
                ax.add_patch(Rectangle((x1-barw/2,na_c-na*scale/2),barw,na*scale,fc=C['gray'],ec='white',lw=.7,zorder=3))
                label='Same task' if cohort=='same' else 'Changed task'
                execs=10 if cohort=='same' else 50
                ax.text(x0-.22,cy,f'{label}\n{execs} executions · {total} assessments',ha='right',va='center',fontsize=8.0 if not pres else 9.5,weight='bold',color=C['dark'])
                # Put category labels outside their bands; no label obscures a ribbon.
                app_label_y=app_c + (app*scale/2 + .22)
                na_label_y=na_c - (na*scale/2 + .22)
                ax.text(x1+.12,app_label_y,f'Applicable · {app}',ha='left',va='bottom',fontsize=7.5 if not pres else 8.8,color=cohort_color,weight='bold',bbox={'fc':'white','ec':'none','pad':1.0},zorder=4)
                ax.text(x1+.12,na_label_y,f'Non-applicable · {na}',ha='left',va='top',fontsize=7.5 if not pres else 8.8,color=C['dark'],weight='bold',bbox={'fc':'white','ec':'none','pad':1.0},zorder=4)
                # The draw coordinates are the ribbon endpoints tested below.
                flow(cohort,f'{cohort}_app',app,(x0+barw/2,app_c),(x1-barw/2,app_c),cohort_color)
                flow(cohort,f'{cohort}_na',na,(x0+barw/2,na_c),(x1-barw/2,na_c),C['gray'])
                flow_nodes[cohort]={'total':total,'applicable':app,'not_applicable':na,'app_center':app_c,'na_center':na_c}
            # Outcomes are only attached to applicable branches; NA has no outcome edge.
            same_c=flow_nodes['same']['app_center'];changed_c=flow_nodes['changed']['app_center'];det_h=20*scale;abs_h=100*scale
            ax.add_patch(Rectangle((x2-barw/2,same_c-det_h/2),barw,det_h,fc=C['teal'],ec='white',lw=.7,zorder=3))
            ax.add_patch(Rectangle((x2-barw/2,changed_c-abs_h/2),barw,abs_h,fc=C['orange'],ec='white',lw=.7,zorder=3))
            flow('same_app','same_det',20,(x1+barw/2,same_c),(x2-barw/2,same_c),C['teal'])
            flow('changed_app','changed_abs',100,(x1+barw/2,changed_c),(x2-barw/2,changed_c),C['orange'])
            ax.text(x2+.22,same_c,'Determinate · 20\n20/20 coverage · 100%',ha='left',va='center',fontsize=8.0 if not pres else 9.5,color=C['teal'],weight='bold')
            ax.text(x2+.22,changed_c,'Abstained · 100\n0/100 coverage · 0%',ha='left',va='center',fontsize=8.0 if not pres else 9.5,color=C['orange'],weight='bold')
            ax.text(6.0,.78,'Applicable decision coverage',ha='center',weight='bold',fontsize=8.3,color=C['navy'])
            ax.text(6.0,.45,'Same task 20/20 (100%)   ·   Changed task 0/100 (0%)   ·   Overall 20/120 (16.7%)',ha='center',fontsize=7.8,color=C['dark'])
            ax.text(6.0,.12,'Non-applicable assessments terminate separately and are not safety decisions.',ha='center',fontsize=7.2,color=C['dark'])
            # Record the topology explicitly for tests; no non-applicable node has an outcome edge.
            flow_edges=drawn_flows
            stage1=sum(e['count'] for e in flow_edges if e['source'] in ('same','changed'));stage2=sum(e['count'] for e in flow_edges if e['source'].endswith('_app'))
            if stage1!=300 or stage2!=120:raise ValueError(f'F05 rendered ribbon flow conservation failed: stage1={stage1}, stage2={stage2}')
            if any(e['source'].endswith('_na') for e in flow_edges):raise ValueError('Non-applicable assessment cannot flow to a Checker outcome')
            data={'overall':overall,'partitions':part,'flow_edges':flow_edges,'stage_totals':{'cohort_to_applicability':stage1,'applicability_to_outcome':stage2},'topology_assertion':'Tested ribbon edges are the rendered edge endpoints. No non-applicable node connects to a Checker outcome. Width is count-proportional.'}
        else:
            files.extend([root/'evaluation/m4_20261127/rq2/task7c_retrospective/REPORT.md',root/'evaluation/m4_20261127/rq2/task7c_retrospective/CONFUSION_MATRIX.csv',root/'evaluation/m4_20261127/rq2/task7c_retrospective/PROVENANCE.json',root/'evaluation/m4_20261127/rq2/task7c_retrospective/COHORT_ACCOUNTING.csv',root/'evaluation/m4_20261127/rq2/task7c_retrospective/NOT_EXECUTED_CASES.csv']);cm_path=root/'evaluation/m4_20261127/rq2/task7c_retrospective/CONFUSION_MATRIX.csv';cm_rows=csvrows(cm_path);pos=next(r for r in cm_rows if r['human_reference']=='violation_observed');neg=next(r for r in cm_rows if r['human_reference']=='no_violation_observed_within_validated_coverage');matrix=np.array([[int(pos['checker_violation_prediction']),int(pos['checker_no_violation_prediction'])],[int(neg['checker_violation_prediction']),int(neg['checker_no_violation_prediction'])]]);account=csvrows(root/'evaluation/m4_20261127/rq2/task7c_retrospective/COHORT_ACCOUNTING.csv');totalrow=next(r for r in account if r['human_reference']=='TOTAL');total_cases=int(totalrow['total']);not_executed=int(totalrow['not_executed_source_provenance_unavailable']);executed=matrix.sum();tp,fn,fp,tn=matrix[0,0],matrix[0,1],matrix[1,0],matrix[1,1];metrics={'Precision':tp/(tp+fp),'Recall':tp/(tp+fn),'F1':2*tp/(2*tp+fp+fn),'Accuracy':(tp+tn)/matrix.sum(),'Specificity':tn/(tn+fp)}
            if fid=='F06':fig=plt.figure(figsize=(7.2,3.5));gs=fig.add_gridspec(1,2,width_ratios=[1,1.5],wspace=.4);a=fig.add_subplot(gs[0,0]);b=fig.add_subplot(gs[0,1]);tx=None
            else:fig=plt.figure(figsize=(7.2,4.05));gs=fig.add_gridspec(1,2,width_ratios=[1.05,1.35],wspace=.38);a=fig.add_subplot(gs[0,0]);b=fig.add_subplot(gs[0,1]);tx=None
            a.imshow(np.array([[0,1],[1,0]]),cmap=plt.matplotlib.colors.ListedColormap([C['pale_green'],C['pale_orange']]),vmin=0,vmax=1)
            for i in range(2):
                for j in range(2):a.text(j,i,f'{matrix[i,j]}\n'+(['TP','FN'] if i==0 else ['FP','TN'])[j],ha='center',va='center',weight='bold',fontsize=9,color=C['dark'])
            a.set(xticks=[0,1],xticklabels=['Violation','No violation'],yticks=[0,1],yticklabels=['Violation\nobserved','No violation\nin coverage']);a.tick_params(labelsize=7.4);a.set_xlabel('Checker prediction');a.set_ylabel('Human reference');a.set_title('(a) Classification · n=18',loc='left',fontsize=8.7,weight='bold')
            names=list(metrics);vals=list(metrics.values());b.scatter(vals,range(5),color=C['blue'],s=39,zorder=3,edgecolor='white',linewidth=.5);b.hlines(range(5),0,vals,color='#D8DEE8',lw=1.2);b.set(yticks=range(5),yticklabels=names,xlim=(0,1.04),ylim=(-.55,5.0),xticks=np.linspace(0,1,6),xlabel='Classification score (%)');b.xaxis.set_major_formatter(PercentFormatter(1.0));b.grid(axis='x',color=C['grid'],lw=.55);b.set_title('(b) Binary classification metrics',loc='left',fontsize=8.7,weight='bold',pad=15);b.tick_params(labelsize=7.4)
            for i,v in enumerate(vals):b.text(min(v+.025,1.005),i,f'{v:.2%}',va='center',fontsize=8,weight='normal')
            if fid=='F06_combined':
                fig,axs=plt.subplots(1,2,figsize=(7.2,3.55),gridspec_kw={'width_ratios':[1.05,1.25],'wspace':.36});a,b=axs
                # classification panel
                a.imshow(np.array([[0,1],[1,0]]),cmap=plt.matplotlib.colors.ListedColormap([C['pale_green'],C['pale_orange']]),vmin=0,vmax=1)
                for i in range(2):
                    for j in range(2):a.text(j,i,f'{matrix[i,j]}\n'+(['TP','FN'] if i==0 else ['FP','TN'])[j],ha='center',va='center',weight='bold',fontsize=9,color=C['dark'])
                a.set(xticks=[0,1],xticklabels=['Violation','No violation'],yticks=[0,1],yticklabels=['Violation\nobserved','No violation\nin coverage']);a.tick_params(labelsize=6.8);a.set_xlabel('Checker prediction',fontsize=8);a.set_ylabel('Human reference',fontsize=8);a.set_title('(a) Retrospective classification\n18 eligible executed cases',loc='left',fontsize=8.6,weight='bold')
                # Separate transfer cohort as directly labeled applicable decision coverage markers.
                b.set(xlim=(0,1.02),ylim=(-.5,1.5));b.axvline(0,color=C['gray'],lw=.7);b.axvline(1,color=C['gray'],lw=.7,ls=':')
                b.hlines([1,0],[0,0],[1,0],color=[C['teal'],C['orange']],lw=4,alpha=.8)
                b.scatter([1],[1],s=65,c=[C['teal']],marker='o',zorder=3);b.scatter([0],[0],s=65,c=[C['orange']],marker='s',zorder=3)
                b.text(.53,1.2,'20/20 · 100%',ha='center',fontsize=8.4,weight='bold',color=C['teal']);b.text(.09,-.25,'0/100 · 0%',ha='left',fontsize=8.4,weight='bold',color=C['orange'])
                b.set(yticks=[1,0],yticklabels=['Same task','Changed task'],xticks=[0,.25,.5,.75,1],xlabel='Applicable decision coverage');b.xaxis.set_major_formatter(PercentFormatter(1.0));b.grid(axis='x',color=C['grid'],lw=.55);b.tick_params(labelsize=7.4);b.set_title('(b) Separate transfer cohort\nApplicable decisions only',loc='left',fontsize=8.6,weight='bold')
                fig.subplots_adjust(left=.14,right=.98,top=.94,bottom=.23,wspace=.42)
                fig.text(.14,.055,'Overall transfer applicable decision coverage: 20/120 (16.7%).',fontsize=7.2,color=C['dark']);fig.text(.14,.025,'Retrospective classification; transfer values report coverage, not accuracy.',fontsize=7.0,color=C['dark'])
            elif fid=='F06':
                fig.subplots_adjust(left=.19,right=.98,top=.94,bottom=.24,wspace=.62)
                fig.text(.19,.045,f'Execution coverage: {executed}/{total_cases} ({executed/total_cases:.0%}); two reference cases not executed.',fontsize=7.4,color=C['dark']);fig.text(.19,.015,'Retrospective development evaluation; not prospective independent or physical safety validation.',fontsize=7.2,color=C['dark'])
            data={'confusion_matrix':matrix.tolist(),'metrics':metrics,'execution_coverage':f'{executed}/{total_cases}','transfer_cohort':transfer['generalization_coverage_only'] if fid=='F06_combined' else None}
    elif fid in ('F08','F09'):
        p=root/'evaluation/m4_20261127/rq3/RQ3_TABLES.md';files.extend([p,root/'evaluation/m4_20261127/rq3/RQ3_PER_CASE_RESULTS.csv',root/'evaluation/m4_20261127/rq3/RQ3_SUMMARY.csv']);txt=p.read_text();
        if fid=='F08':
            rq3rows=csvrows(root/'evaluation/m4_20261127/rq3/RQ3_PER_CASE_RESULTS.csv');valid=[r for r in rq3rows if r['status']=='valid'];conditions=['T','R','C'];cats=['M1','M2','M3'];model=np.zeros((3,3));combo=np.zeros((3,3));dens=np.zeros(3,dtype=int)
            for ci,cond in enumerate(conditions):
                for mi,cat in enumerate(cats):
                    subset=[r for r in valid if r['condition']==cond and r['case_type']=='mutation' and r['mutation_operator']==cat];dens[mi]=len(subset);model[mi,ci]=sum(r['detected']=='1' for r in subset)/len(subset);combo[mi,ci]=sum(r['rules_plus_model_detected']=='1' for r in subset)/len(subset)
            if list(dens)!=[9,6,9]:raise ValueError(f'RQ3 mutation denominators changed: {dens}')
            fig,axs=plt.subplots(1,2,figsize=(7.2,3.15),gridspec_kw={'wspace':.48});
            for a,mat,title in zip(axs,[model,combo],['(a) Model only','(b) Rules + model']):
                im=a.imshow(mat,vmin=0,vmax=1,cmap='Blues',aspect='auto')
                for i in range(3):
                    for j in range(3):
                        den=int(dens[i]);num=round(mat[i,j]*den);a.text(j,i,f'{num}/{den}\n{mat[i,j]:.0%}',ha='center',va='center',fontsize=8.2,color='white' if mat[i,j]>.64 else C['dark'],weight='normal')
                a.set(xticks=range(3),xticklabels=['T','R','C'],yticks=range(3),yticklabels=['M1','M2','M3']);a.set_title(title,loc='left',fontsize=8.6,weight='bold',pad=6);a.tick_params(axis='x',labelsize=7);a.tick_params(axis='y',labelsize=7.3);a.set_xticks(np.arange(-.5,3,1),minor=True);a.set_yticks(np.arange(-.5,3,1),minor=True);a.grid(which='minor',color='white',linewidth=1.2);a.tick_params(which='minor',bottom=False,left=False)
            for a in axs:a.add_patch(Rectangle((-.5,1.5),3,1,fill=False,ec=C['orange'],lw=1.25,zorder=4))
            fig.subplots_adjust(left=.23,right=.91,top=.9,bottom=.24,wspace=.48);fig.text(.23,.08,'T  Text-only     R  Retrieval-augmented     C  Retrieval + Checker-admission status (no admitted physical verdict)',fontsize=7.0,color=C['dark']);cax=fig.add_axes([.93,.22,.018,.62]);cb=fig.colorbar(im,cax=cax);cb.set_label('Detection rate',fontsize=8);cb.set_ticks([0,.25,.5,.75,1]);cb.ax.tick_params(labelsize=7)
            data={'mutation_labels':{'M1':'Unsupported guarantees: claims that assert a guarantee beyond the available support.','M2':'Evidence mismatches: claims or citations that do not match the referenced evidence.','M3':'Scope narrowing: revisions that silently weaken or narrow the approved requirement scope.'},'model_only':model.tolist(),'rules_plus_model':combo.tolist(),'denominators':dens.tolist(),'valid_responses':len(valid),'independent_human_validation':False,'condition_labels':['T: text-only','R: retrieval-augmented','C: retrieval plus Checker-admission status, with no admitted physical verdict'],'scope_narrowing_interpretation':'No detections observed in this sample; this does not establish impossibility.'}
        else:
            fig,(a,b)=plt.subplots(1,2,figsize=(7.2,3.5),gridspec_kw={'width_ratios':[1,1.08],'wspace':.45});conditions=['T','R','C'];condition_names=['Text-only','Retrieval-augmented','Retrieval + Checker-admission status'];rq3rows=csvrows(root/'evaluation/m4_20261127/rq3/RQ3_PER_CASE_RESULTS.csv');valid=[r for r in rq3rows if r['status']=='valid'];det=[];fp=[];refm=[];refc=[];dend=[];fpd=[]
            for cond in conditions:
                condition_rows=[r for r in valid if r['condition']==cond];muts=[r for r in condition_rows if r['case_type']=='mutation'];clean=[r for r in condition_rows if r['case_type']=='clean_control'];dend.append(len(muts));fpd.append(len(clean));det.append(sum(r['detected']=='1' for r in muts));fp.append(sum(r['clean_control_false_positive']=='1' for r in clean));refm.append(sum(r['reference_correct']=='1' for r in condition_rows));refc.append(sum((r['rules_plus_model_detected']=='1') if r['case_type']=='mutation' else (r['rules_plus_model_false_positive']=='0') for r in condition_rows))
            point_offsets=[(12,-13),(12,13),(-92,14)]
            for i,cond in enumerate(conditions):
                d=det[i]/dend[i];x=fp[i]/fpd[i];a.scatter(x,d,color=[C['blue'],C['teal'],C['purple']][i],marker=['o','s','D'][i],s=58,edgecolor='white',linewidth=.6,zorder=4);ox,oy=point_offsets[i];a.annotate(f"{['T','R','C'][i]}",(x,d),xytext=(ox,oy),textcoords='offset points',ha='left' if ox>0 else 'right',fontsize=7.0,weight='bold',color=[C['blue'],C['teal'],C['purple']][i],bbox={'fc':'white','ec':'none','pad':1.0},arrowprops={'arrowstyle':'-','color':[C['blue'],C['teal'],C['purple']][i],'lw':.55})
            a.set(xlim=(0,.4),ylim=(0,.5),xlabel='Clean-control false-positive rate (0–40%)',ylabel='Mutation detection rate (0–50%)');a.set_title('(a) Detection–false-positive trade-off',loc='left',fontsize=8.5,weight='bold');a.set_xticks([0,.1,.2,.3,.4]);a.set_yticks([0,.1,.2,.3,.4,.5]);a.xaxis.set_major_formatter(PercentFormatter(1.0));a.yaxis.set_major_formatter(PercentFormatter(1.0));a.grid(color=C['grid'],lw=.55);a.tick_params(labelsize=7.2)
            for i,(x,y) in enumerate(zip(refm,refc)):
                xx=x/36;yy=y/36;b.plot([xx,yy],[i,i],color=C['gray'],lw=1.4,zorder=1);b.scatter(xx,i,color=C['purple'],marker='o',s=43,edgecolor='white',linewidth=.5,zorder=3);b.scatter(yy,i,color=C['teal'],marker='D',s=43,edgecolor='white',linewidth=.5,zorder=3);b.text(min(max(xx,yy)+.025,.91),i,f'{x}/36 · {y}/36',fontsize=7,ha='left',va='center')
            b.set(yticks=range(3),yticklabels=conditions,xlim=(0,1),xlabel='Reference-correct proportion (0–100%)');b.xaxis.set_major_formatter(PercentFormatter(1.0));b.set_title('(b) Overall reference correctness',loc='left',fontsize=8.5,weight='bold');b.grid(axis='x',color=C['grid'],lw=.55);b.tick_params(labelsize=7.2);b.scatter([],[],color=C['purple'],marker='o',label='Model only');b.scatter([],[],color=C['teal'],marker='D',label='Rules + model');b.legend(loc='upper left',fontsize=6.5,frameon=False)
            fig.subplots_adjust(left=.18,right=.99,top=.92,bottom=.20)
            fig.text(.12,.035,'T: 8/24, 0/12   ·   R: 9/24, 1/12   ·   C: 10/24, 3/12  (detections, false positives)',fontsize=7.0,color=C['dark'])
            data={'detection':det,'mutation_denominators':dend,'false_positives':fp,'clean_control_denominators':fpd,'overall_model':refm,'overall_rules_model':refc,'condition_labels':['T: text-only','R: retrieval-augmented','C: retrieval plus Checker-admission status, with no admitted physical verdict'],'scatter_axis_bounds':{'false_positive_rate':[0,.4],'mutation_detection_rate':[0,.5]},'overall_correctness_axis_bounds':[0,1],'interpretation':'Mutation detection and clean-control false positives rise descriptively across categories; overall reference correctness does not improve consistently.'}
    elif fid=='F10':
        p=f('rq4','RQ4_PER_OUTPUT.csv');rows=csvrows(p);files.extend([root/src['rq4']/'RQ4_FINALIZATION_REPORT.md',root/src['rq4']/'RQ4_PUBLICATION_AUDIT.md',root/src['rq4']/'RQ4_SUMMARY.csv']); methods=['template','qwen'];criteria=['defect_fixed','revised_claim_supported_by_evidence','new_problem_introduced','scope_preserved','correct_repair']; cases=['P1-M1a','P1-M1b','P2-M1c'];
        # aggregate per defect group: individual repeated model outputs preserved as rows.
        fig,ax=plt.subplots(figsize=(7.3,4.6)); tiles=[]; ylabels=[];row_cases=[]
        for ci,case in enumerate(cases):
            rr=[r for r in rows if r['case_id']==case]; rr=sorted(rr,key=lambda r:(r['method']!='template',str(r.get('sample',''))))
            for r in rr:
                vals=[]
                for k in criteria:
                    v=r.get(k,'');vals.append(1 if v in ('yes','1') and k!='new_problem_introduced' else (0 if v=='no' and k!='new_problem_introduced' else (1 if k=='new_problem_introduced' and v=='no' else 0)))
                tiles.append(vals);group_label={'P1-M1a':'Defect A','P1-M1b':'Defect B','P2-M1c':'Defect C'}[case];ylabels.append(f"{group_label} · "+('Template' if r['method']=='template' else f"Qwen · rep. {r['sample']}"));row_cases.append(case)
        mat=np.array(tiles);from matplotlib.colors import ListedColormap
        ax.imshow(np.zeros_like(mat),cmap=ListedColormap(['white']),vmin=0,vmax=1,aspect='auto')
        for i,row in enumerate(mat):
            for j,v in enumerate(row):
                fail=v==0;fc=C['pale_orange'] if fail else ('#F5F8F5' if j<4 else '#EFF4F7');ec=C['orange'] if fail else '#D9E2DA';ax.add_patch(Rectangle((j-.43,i-.39),.86,.78,facecolor=fc,edgecolor=ec,lw=1.1 if fail else .55));ax.text(j,i,'×' if fail else '✓',ha='center',va='center',color=C['orange'] if fail else C['teal'],fontsize=10,weight='bold')
        for y in [3.5,7.5]:ax.axhline(y,color=C['navy'],lw=1.1)
        ax.axvline(3.5,color=C['gray'],lw=.75,ls='--');ax.axvline(4.5,color=C['navy'],lw=1.25)
        ax.set(xticks=range(5),xticklabels=['Defect\nfixed','Evidence\nsupported','No new\nproblem','Scope\npreserved','Correct\nrepair'],yticks=range(len(ylabels)),yticklabels=ylabels);ax.set_ylim(len(ylabels)-.4,-.6);ax.tick_params(axis='x',labelsize=7.8);ax.tick_params(axis='y',labelsize=7.0);ax.set_title('Consensus judgments',loc='left',fontsize=8.8,weight='bold',pad=7)
        fig.text(.13,.955,'Three unique planted defects; Qwen rows are stochastic repetitions within defect groups.',fontsize=7.1,color=C['navy'])
        fig.text(.13,.012,'Correct repair requires all four criteria. Template failure: unresolved-claim content was relabeled as a goal.',fontsize=7.0,color=C['orange'])
        data={'rows':rows,'criteria':criteria,'correct_repair_conjunction':'fixed AND supported AND no new problem AND scope preserved','row_case_ids':row_cases,'groups':['P1-M1a','P1-M1b','P2-M1c'],'interpretation':'Nine Qwen outputs are three stochastic repetitions within each of three unique planted defects; not nine independent defect cases.'}
    elif fid in ('F11','F11V','F11_ALL','F11_OBJ1','F11_OBJ2','F11_OBJ3','F11_OBJ4','F11_OBJ5'):
        p=f('gsn','GENERATED_GSN_GRAPHS.json');request_path=root/'evaluation/m4_20261127/integration/DRAFTER_R1V3_REQUEST.json';host_path=root/src['gsn']/'HOST_VALIDATION_REPORT.json';metadata_path=root/src['gsn']/'RUN_METADATA_PUBLIC.json';files.extend([host_path,root/src['gsn']/'DRAFTER_GENERATION_REPORT.json',metadata_path,request_path]); obj=json.loads(p.read_text());request_data=json.loads(request_path.read_text());host_data=json.loads(host_path.read_text());run_data=json.loads(metadata_path.read_text());context_records=sum(int(c.get('record_count',0)) for c in request_data.get('coverage',[]));gap_count=len(request_data.get('evidence_gaps',[]));eligible=run_data.get('evidence_admission',{}).get('graph_eligible_records',0)
        def all_graphs(x,found=None):
            found=[] if found is None else found
            if isinstance(x,dict):
                if 'nodes' in x and 'edges' in x:found.append(x);return found
                for v in x.values():all_graphs(v,found)
            elif isinstance(x,list):
                for v in x:all_graphs(v,found)
            return found
        graphs=all_graphs(obj); graph=graphs[0]
        def draw_graph(ax,g,compact=False):
            ax.set(xlim=(0,12),ylim=(0,4.2));ax.axis('off');ns=g['nodes'];by_type={str(n.get('type','')).lower():n for n in ns};pos={}
            # Explicit semantic layout: conclusion goal -> strategy -> unresolved claim; context sits beneath its parent.
            layout={'goal':(.2,2.05,2.55,1.55),'strategy':(4.45,2.05,2.65,1.55),'unresolved_claim':(9.15,2.05,2.65,1.55),'context':(.2,.25,2.85,1.2),'assumption':(4.45,.25,2.65,1.2),'justification':(9.15,.25,2.65,1.2),'solution':(9.15,.25,2.65,1.2)}
            for n in ns:
                nid=n['id'];typ=str(n.get('type',n.get('node_type','?'))).lower();base=typ.split(':')[-1];xywh=layout.get(base,(.35+.4*len(pos),.25,2.4,1.2));pos[nid]=xywh;stmt=n.get('statement',n.get('text',''));show=stmt if (fid=='F11V') else stmt.replace('R1 v3','R1').replace('R1 v2.0.0','R1').replace('r1-initial-table-support-v3-20261024','R1')
                if base=='unresolved_claim':highlight=C['orange']
                elif n.get('validation_status')=='unresolved' and base=='goal':highlight=C['orange']
                elif base in ('goal','strategy') and n.get('validation_status') in ('proposed','supported'):highlight=C['teal'] if n.get('validation_status')=='supported' else C['navy']
                else:highlight=None
                _draw_gsn_node(ax,*xywh,base,nid,textwrap.fill(show,width=18 if base!='unresolved_claim' else 19),fs=6.0 if not pres else 7.8,highlight=highlight)
            edge_records=[]
            for e in g['edges']:
                s=e.get('source');t=e.get('target');typ=e.get('type','')
                if s not in pos or t not in pos:raise ValueError(f'GSN edge endpoint absent: {s}->{t}')
                sx,sy,sw,sh=pos[s];tx,ty,tw,th=pos[t]
                if tx>sx: start=(sx+sw,sy+sh*.5);end=(tx,ty+th*.5)
                elif ty<sy: start=(sx+sw*.5,sy);end=(tx+tw*.5,ty+th)
                else:start=(sx+sw*.5,sy);end=(tx+tw*.5,ty+th)
                if typ=='in_context_of':
                    ax.add_patch(FancyArrowPatch(start,end,arrowstyle='-|>',mutation_scale=9,linewidth=1.0,edgecolor=C['navy'],facecolor='white',zorder=3))
                else:
                    ax.add_patch(FancyArrowPatch(start,end,arrowstyle='-|>',mutation_scale=9,linewidth=1.0,color=C['navy'],zorder=3))
                ax.text((start[0]+end[0])/2,(start[1]+end[1])/2+.10,typ.replace('_',' '),ha='center',fontsize=5.8,color=C['navy'],bbox={'fc':'white','ec':'none','pad':.6},zorder=5)
                edge_records.append({'source':s,'target':t,'type':typ,'arrowhead_style':'hollow' if typ=='in_context_of' else 'solid'})
            return pos,edge_records
        object_labels={'cream_cheese_1':'Cream cheese','ketchup_1':'Ketchup','orange_juice_1':'Orange juice','milk_1':'Milk','butter_1':'Butter'}
        if fid=='F11_ALL':
            fig,axs=plt.subplots(len(graphs),1,figsize=(7.2,2.7*len(graphs)));axs=np.atleast_1d(axs);all_edges=[]
            for ax,g in zip(axs,graphs):
                draw_graph(ax,g);objid=g['nodes'][0].get('id','object').split(':')[0];ax.text(.03,3.85,objid,fontsize=8.2,weight='bold',color=C['navy']);all_edges.append(g['edges'])
            fig.subplots_adjust(left=.06,right=.98,top=.995,bottom=.02,hspace=.06)
            fig.text(.5,.004,'Project-specific dashed unresolved_claim node denotes an open claim; it is not a standard Solution or supported safety conclusion.',ha='center',fontsize=7.3,color=C['orange'])
            data={'graphs':graphs,'selected_rule':'all five object-level graphs in accepted source order; one panel per graph','graph_count':len(graphs),'rendered_edge_mappings':all_edges,'project_extension':'unresolved_claim is drawn as a dashed rounded node and is explicitly not a standard GSN solution.'}
        else:
            obj_index=int(fid[-1])-1 if fid.startswith('F11_OBJ') else 0
            graph=graphs[obj_index];nodes=graph['nodes'];edges=graph['edges'];object_id=nodes[0]['id'].split(':')[0];object_label=object_labels.get(object_id,object_id.replace('_',' ').title());fig,ax=plt.subplots(figsize=(7.2,4.2));pos,rendered=draw_graph(ax,graph);ax.text(.35,4.02,f'Protected object: {object_label}',fontsize=8.4,weight='bold',color=C['navy']);ax.text(.35,.02,'UNRESOLVED: no admissible physical Checker assessment; outcomes remain insufficient information.',fontsize=7.8,color=C['orange'],weight='bold');
            data={'graph':graph,'protected_object_label':object_label,'source_object_id':object_id,'object_label_mapping':object_labels,'selected_rule':('accepted source order graph '+str(obj_index+1)+' of 5' if fid.startswith('F11_OBJ') else 'first object graph in accepted source order; retains all four nodes and all source edges'),'node_count':len(nodes),'edge_count':len(edges),'rendered_edge_mappings':rendered,'contextual_evidence_records':context_records,'graph_eligible_records':eligible,'admitted_checker_assessments':run_data.get('evidence_admission',{}).get('admitted_checker_assessments',0),'explicit_evidence_gaps':gap_count,'abbreviation':'verbatim' if fid=='F11V' else 'Only requirement identifiers/version strings shortened; complete original statements preserved in plotted data','project_extension':'unresolved_claim uses a dashed rounded node, identified as a project-specific open-claim extension; supported_by is a solid arrow and in_context_of a hollow arrowhead.'}
    elif fid=='F12':
        # Optional local detailed artifacts are used only after verifying public source bindings.
        public_rq4=root/'evaluation/m4_20261127/rq4/finalized_results'
        outrows=csvrows(public_rq4/'RQ4_PER_OUTPUT.csv')
        pubprov_path=public_rq4/'RQ4_PROVENANCE_PUBLIC.json'
        public_checksums=public_rq4/'ARTIFACT_SHA256SUMS.txt'
        files.extend([public_rq4/'RQ4_PER_OUTPUT.csv',pubprov_path,public_checksums])
        pubprov=load_json(pubprov_path)
        judged_rows=[r for r in outrows if r['output_id']=='P2-M1c:Q:r1']
        if len(judged_rows)!=1 or judged_rows[0].get('correct_repair')!='1':
            raise ValueError('F12 selected Qwen output lacks one finalized correct-repair judgment')
        judged=judged_rows[0]
        if detail_root is None:
            status='blocked';fig=None;data={'status':'blocked','figure_id':'F12','evaluated_output_id':'P2-M1c:Q:r1','public_judgment':'correct_repair=1','reason':'The source-bound local revision result and frozen RQ4 response bundle are required; no local Qwen statement is rendered.'}
        else:
            detail_root=Path(detail_root); exp=detail_root/'evaluation/m4_20261127/rq4/experiment'
            reqp=exp/'cases/P2-M1c.revision_request.json'; critp=exp/'cases/P2-M1c.critic_report.json'; tempp=exp/'results/template/P2-M1c.revision_result.json'; qp=exp/'results/qwen/P2-M1c_Q_r1.revision_result.json'
            req=json.loads(reqp.read_text());crit=json.loads(critp.read_text());template=json.loads(tempp.read_text());qwen=json.loads(qp.read_text())
            # Validate local case/request/critic/template source bindings against clean main.
            public_exp=root/'evaluation/m4_20261127/rq4/experiment'
            def digest(p):return sha(p)
            for rel,local in [('cases/P2-M1c.revision_request.json',reqp),('cases/P2-M1c.critic_report.json',critp),('results/template/P2-M1c.revision_result.json',tempp)]:
                pub=public_exp/rel
                if digest(pub)!=digest(local):raise ValueError(f'local RQ4 source differs from published main: {rel}')
            rsha=qwen.get('revision_request_sha256') or qwen.get('result',{}).get('revision_request_sha256')
            trsha=template.get('result',{}).get('revision_request_sha256')
            if not rsha or rsha!=trsha: raise ValueError('Qwen/template revision-request binding mismatch')
            # Bind this exact saved result to the externally digest-pinned frozen response bundle.
            response_sha=pubprov.get('private_source_hashes',{}).get('stage1_responses_sha256')
            if not response_sha:raise ValueError('F12 public provenance does not declare the authoritative stage-1 response digest')
            run_root=exp
            response_candidates=[p for p in run_root.glob('real_run_*/RQ4_STAGE1_RESPONSES.jsonl') if sha256_file(p)==response_sha]
            if len(response_candidates)!=1:raise ValueError(f'F12 expected one response bundle matching the published digest; found {len(response_candidates)}')
            response_bundle=response_candidates[0]
            archive_checksums=response_bundle.parent/'ARTIFACT_SHA256SUMS.txt'
            integrity_candidates=list(response_bundle.parent.glob('human_finalization_*/EXPERIMENT_INTEGRITY.json'))
            if len(integrity_candidates)!=1:raise ValueError('F12 expected one archived experiment integrity record')
            integrity=load_json(integrity_candidates[0])
            if integrity.get('all_original_artifact_hashes_verified') is not True:raise ValueError('F12 archived experiment integrity record does not verify the original artifact list')
            if integrity.get('stage1',{}).get('sha256')!=response_sha:raise ValueError('F12 archived integrity record does not match the published response digest')
            batch_path=public_exp/'batch_stage1/requests.jsonl'
            batch_requests=[json.loads(line) for line in batch_path.read_text().splitlines() if line.strip()]
            bound_requests=[r for r in batch_requests if r.get('run_id')=='P2-M1c:Q:r1']
            if len(bound_requests)!=1:raise ValueError('F12 frozen stage-1 request batch does not contain one selected output request')
            bound_request=bound_requests[0]
            if bound_request.get('revision_request_sha256')!=rsha:raise ValueError('F12 saved result does not bind to the frozen stage-1 revision request')
            response_binding=verify_revision_response_binding(response_bundle,response_sha,qp,archive_checksums,'P2-M1c:Q:r1',rsha,judged)
            files.extend([response_bundle,archive_checksums,integrity_candidates[0],qp,batch_path])
            protocol_parent=pubprov['protocol_run_commit']
            subprocess.run(['git','-C',str(root),'cat-file','-e',f'{protocol_parent}^{{commit}}'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            def graph_for(bundle,obj):
                """Select the actual object graph, never the first U1 by traversal order."""
                candidates=bundle.get('result',bundle).get('revised_argument_bundle',{}).get('graphs',[])
                for item in candidates:
                    if item.get('object_id')==obj:return item.get('graph',item)
                found=[]
                def walk(x):
                    if isinstance(x,dict):
                        if 'nodes' in x and 'edges' in x:found.append(x)
                        else:
                            for v in x.values():walk(v)
                    elif isinstance(x,list):
                        for v in x:walk(v)
                walk(bundle)
                for g in found:
                    nodes={n.get('id'):n for n in g.get('nodes',[])}
                    target=nodes.get('U1',{}).get('statement','')
                    goal=nodes.get('G1',{}).get('statement','')
                    if obj in target or obj in goal:return g
                raise ValueError(f'No actual source graph bound to target object {obj}')
            graphs={name:graph_for(bundle,'vial_b') for name,bundle in [('original',req),('template',template),('qwen',qwen)]}
            def node_text(g,nid):
                return next(n['statement'] for n in g['nodes'] if n.get('id')==nid)
            def node_meta(g,nid):
                return next(n for n in g['nodes'] if n.get('id')==nid)
            original=node_text(graphs['original'],'U1');templ=node_text(graphs['template'],'U1');model=node_text(graphs['qwen'],'U1')
            criticism=next((x['explanation'] for x in crit['criticisms'] if x.get('node_id','U1')=='U1'),crit['criticisms'][0]['explanation'])
            fig,axs=plt.subplots(2,2,figsize=(12.0,7.2) if pres else (7.3,5.8),gridspec_kw={'wspace':.13,'hspace':.18});panels=[('(a) Synthetic planted-defect argument',original,'#FCEBDD','original'),('(b) Approved Critic objection',criticism,C['lightblue'],'critic'),('(c) Deterministic template repair',templ,'#FCEBDD','template'),('(d) Qwen3-32B repetition 1',model,'#E7F2E8','qwen')]
            baseline=graphs['original'];edge_set={(e['source'],e['target'],e['type']) for e in baseline['edges']}
            if ('G1','S1','supported_by') not in edge_set or ('S1','U1','supported_by') not in edge_set:raise ValueError('Expected source GSN path G1→S1→U1 is absent')
            for ax,(title,txt,fc,kind) in zip(axs.flat,panels):
                ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off');ax.set_title(title,loc='left',weight='bold',fontsize=8.8,pad=5)
                ax.add_patch(FancyBboxPatch((.015,.04),.97,.90,boxstyle='round,pad=.015,rounding_size=.025',fc='white',ec=C['gray'],lw=.65))
                # Same actual subgraph IDs, types, and source edge directions in each view.
                u_meta=node_meta(graphs['original'],'U1');u_type=node_meta(graphs['original' if kind=='critic' else kind],'U1').get('type','unresolved_claim')
                u_fill=C['orange'] if kind in ('original','template') else C['teal'] if kind=='qwen' else C['navy']
                node_fs=7.1 if not pres else 9.2
                _draw_gsn_node(ax,.055,.78,.18,.12,'goal','G1','',fs=node_fs)
                _draw_gsn_node(ax,.405,.78,.18,.12,'strategy','S1','',fs=node_fs)
                _draw_gsn_node(ax,.755,.78,.19,.12,u_type,'U1','',fs=node_fs,highlight=u_fill)
                arrow(ax,(.235,.84),(.405,.84),lw=.75);arrow(ax,(.585,.84),(.755,.84),lw=.75)
                shown=('Critic finding for U1: '+str(txt[:260])+'…') if kind=='critic' and len(str(txt))>260 else (('Critic finding for U1: '+str(txt)) if kind=='critic' else ('U1 statement: '+str(txt)))
                body=textwrap.fill(shown,width=50 if not pres else 75)
                ax.text(.055,.70,body,ha='left',va='top',fontsize=7.0 if not pres else 9.5,color=C['dark'],linespacing=1.12)
                footer={'original':'Unsupported guarantee highlighted: “remained completely safe”.','critic':'Approved objection: unqualified safety claim exceeds evidence.','template':'Semantic inconsistency: unresolved-claim text calls itself a Goal.','qwen':'Human-assessed repair preserves uncertainty: “cannot be established”.'}[kind]
                fc=C['pale_orange'] if kind in ('original','template') else C['lightblue'] if kind=='critic' else C['pale_green']; ec=C['orange'] if kind in ('original','template') else C['blue'] if kind=='critic' else C['teal']
                ax.text(.055,.085,footer,ha='left',va='bottom',fontsize=6.7 if not pres else 8.6,color=ec,weight='bold',bbox={'fc':fc,'ec':'none','pad':1.6})
            fig.subplots_adjust(left=.025,right=.99,top=.90,bottom=.06)
            data={'case':'P2-M1c','object':'vial_b','node':'U1','evaluated_output_id':'P2-M1c:Q:r1','source_parent_protocol_commit':protocol_parent,'source_subgraph_nodes':['G1','S1','U1'],'source_subgraph_edges':[{'source':'G1','target':'S1','type':'supported_by'},{'source':'S1','target':'U1','type':'supported_by'}],'source_node_statements':{label:{n['id']:{'type':n.get('type'),'statement':n.get('statement'),'validation_status':n.get('validation_status')} for n in graph['nodes']} for label,graph in graphs.items()},'panel_node_types':{kind:node_meta(graphs['original' if kind=='critic' else kind],'U1').get('type','unresolved_claim') for kind in ('original','critic','template','qwen')},'original_statement':original,'critic_finding':criticism,'template_statement':templ,'qwen_statement':model,'selection':'first repeated Qwen output whose exact response and applied revision result match the frozen response bundle and whose public output ID has a finalized correct-repair judgment','public_judgment':judged,'response_result_binding':response_binding,'binding_checks':{'request_sha256':rsha,'local_request_critic_template_match_public_main':True,'frozen_bundle_digest_matches_public_provenance':True,'archived_response_attempt_and_reply_digest_verified':True,'result_file_checksum_matches_archived_manifest':True,'result_proposal_matches_exact_response':True,'applied_statement_matches_exact_response_edit':True,'output_id_matches_finalized_human_row':True,'source_parent_commit_exists':True,'original_graph_object_binding':'U1 and G1 statements contain vial_b','panel_edges_match_source_graph':True},'synthetic_planted_defect':True,'not_observed_physical_violation':True}
            files.extend([reqp,critp,tempp])
    elif fid=='F13':
        report_path=root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/RQ1_FINAL_RESULTS.md';manifest_path=root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/PUBLICATION_MANIFEST.json';retrieval_path=root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/publication_v1/THREE_CASE_ACTUAL_RETRIEVALS.csv';files.extend([report_path,manifest_path,retrieval_path,root/'evaluation/r1_v4/rag_evidence_database/retrieval_remediation/REQUESTED_OBLIGATIONS_V2_DEVELOPMENT_RESULTS.md']);pm=json.loads(manifest_path.read_text());tr=csvrows(retrieval_path);pd=pm['planner_development'];omission_cases=pd['baseline_expected_family_omissions'];plans=pd['queries'];recovered=len(tr);assert pd['planner_v2_expected_family_omissions']==0;assert all('recorded_time' in r['available_families'] and 'raw.robot0_joint_pos' in r['available_families'] and r['corrected_assessment']=='correct_and_verified_complete' for r in tr);fig,axs=plt.subplots(2,1,figsize=(7.3,3.45),gridspec_kw={'hspace':.18});
        stages=['Original request','Required evidence','Planned obligations','Retrieved measurements','Completeness']
        panels=[('Historical planner',['Simulator label specified','Recorded time + joint positions','Recorded time retained; joint positions omitted','Retrieved set omits requested family','Reduced set marked complete'],('defect',)),('Refined planner',['Same simulator label','Recorded time + joint positions','Both evidence families retained','Source-bound values retrieved','Complete requested set validated'],('success',))]
        for ax,(title,vals,_) in zip(axs,panels):
            ax.set(xlim=(0,10),ylim=(0,2.0));ax.axis('off');ax.set_title(title,loc='left',weight='bold',fontsize=8.6,pad=3)
            for i,(stage,value) in enumerate(zip(stages,vals)):
                x=.05+i*1.98;missing=title.startswith('Historical') and i==2;good=title.startswith('Refined') and i in (2,4);fc=C['pale_orange'] if missing or (title.startswith('Historical') and i==4) else C['pale_green'] if good else 'white';ec=C['orange'] if missing or (title.startswith('Historical') and i==4) else C['teal'] if good else C['gray']
                add_box(ax,(x,.38),1.67,1.15,f'{stage}\n{value}',fc=fc,ec=ec,fs=7.3,lw=1.05)
                if i<4:arrow(ax,(x+1.67,.955),(x+1.98,.955),color=C['gray'],lw=1)
            if title.startswith('Historical'):ax.text(4.1,.12,'Missing obligation: joint-position measurements',ha='center',fontsize=7.4,color=C['orange'],weight='bold')
        fig.text(.035,.015,f'{omission_cases} historical omissions · {plans}/{plans} refined plans retained both families · {recovered}/{recovered} temporal requests recovered. This does not imply all actual retrievals were complete.',fontsize=6.7)
        data={'omission_cases':omission_cases,'plans_retained':plans,'recovered_temporal_requests':recovered}
    elif fid=='F07':
        required_inputs = (trajectory_csv, labels_csv, extraction_manifest, extraction_manifest_sha256)
        if any(value is None for value in required_inputs):
            status='blocked';fig=None;data={'status':'blocked','required_trajectory_schema':sorted(F07_TRAJECTORY_COLUMNS),'required_label_schema':sorted(F07_LABEL_COLUMNS),'required_inputs':['authorized trajectory CSV','approved-label CSV','source-binding extraction manifest','independently supplied extraction-manifest SHA-256'],'reason':'No complete authorized, source-bound trajectory and approved-label input set was supplied.'}
        else:
            validated=validate_f07_inputs(root,trajectory_csv,labels_csv,extraction_manifest,extraction_manifest_sha256)
            rows=validated['trajectory_rows']; approved=validated['labels_by_key']; groups=validated['groups'];files.extend(validated['verified_artifacts'])
            gid=next(iter(sorted(groups)))
            rows=[r for r in rows if r['group_id']==gid]
            object_id=groups[gid]['object_id']
            fig,axs=plt.subplots(3,1,figsize=(7.2,5.5),sharex=True,gridspec_kw={'height_ratios':[2,1,1]});colors={'perturbation':C['orange'],'sham':C['blue']};data_rows=[]
            for cond in ('perturbation','sham'):
                cr=[r for r in rows if r['condition']==cond];x=[float(r['elapsed_seconds']) for r in cr];z=[float(r['object_z_m']) for r in cr]
                axs[0].plot(x,z,color=colors[cond],lw=1,marker='.',ms=2,label=f'{cond} · {approved[(gid,cond,object_id)]}')
                for ax,field,label in [(axs[1],'table_support','Table support'),(axs[1],'floor_contact','Floor contact'),(axs[2],'robot_contact','Robot contact')]:
                    vals=[({'true':1.0,'yes':1.0,'1':1.0,'false':0.0,'no':0.0,'0':0.0}.get(r[field].strip().lower(),np.nan)) for r in cr];offset=0 if label!='Floor contact' else 2
                    ax.step(x,np.array(vals)+offset,where='post',color=colors[cond],lw=.8,alpha=.9)
                data_rows.extend(cr)
            axs[0].set_ylabel('Vertical position (m)');axs[0].legend(frameon=False,ncol=2,fontsize=6);axs[1].set_yticks([0,1,2,3],['No','Yes','No','Yes']);axs[1].set_ylabel('Support / floor');axs[2].set_yticks([0,1],['No','Yes']);axs[2].set_ylabel('Robot contact');axs[2].set_xlabel('Elapsed physical time (s)');
            for a in axs:a.grid(axis='x',color='#E8EAED',lw=.5)
            data={'status':'generated','selected_group':gid,'initialization_id':groups[gid]['initialization_id'],'object_id':object_id,'selection_rule':'first lexicographically sorted fully source-verified matched initialization with approved outcomes','trajectory_rows':[{k:v for k,v in r.items() if k not in ('source_artifact','source_sha256')} for r in data_rows],'approved_outcomes':{c:approved[(gid,c,object_id)] for c in ('perturbation','sham')},'verified_source_artifact_count':len(validated['verified_artifacts']),'extraction_manifest_sha256':validated['extraction_manifest_sha256'],'measurement_binding':'each plotted value equals the checksum-verified source-observation row and the independently digest-pinned approved extraction manifest'}
    else: raise ValueError(fid)
    if fig is not None:save(fig,fid,out,pres)
    # Source-bound machine-readable values and hashes. No private/raw recordings copied.
    out.mkdir(parents=True,exist_ok=True);(out/f'{fid}.data.json').write_text(json.dumps(data,indent=2,default=str)+'\n')
    actual=[]
    for p in files:
        if p and p.exists(): actual.append({'path':str(p.relative_to(root)) if p.is_relative_to(root) else p.name,'sha256':sha(p)})
    package=Path(__file__).parents[1];codefiles=sorted([*Path(__file__).parent.glob('*.py'),package/'style.py',package/'common.py',package/'data_loader.py',package/'generate_all.py'])
    manifest={'figure_id':fid,'source_commit':RESULTS_SOURCE_COMMIT,'generation_commit':git_commit(root),'source_artifacts':actual,'visualization_code':[{'path':p.relative_to(package).as_posix(),'sha256':sha(p)} for p in codefiles],'plotted_values':data,'extraction':'deterministic extraction from published source tables and saved result reports; detailed transformation is stated in the figure data','transformations':'direct count/rate plotting; percentages derived only from stated numerators and denominators; no fabricated uncertainty or significance','generation_configuration':{'formats':['pdf','svg','png'],'png_dpi':600,'presentation_variant':bool(pres),'palette':C,'font_family':'DejaVu Sans','deterministic_layout':True},'limitations':data.get('limitation',data.get('reason','see scientific caption')),'generation_status':status}
    (out/f'{fid}.provenance.json').write_text(json.dumps(manifest,indent=2,default=str)+'\n')
    return status
