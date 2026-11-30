"""Build manuscript-size review PDF and contact sheets with bounded page geometry."""
from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from PIL import Image, ImageDraw, ImageFont

FIGURES = [
    ('F01', 'F01_framework_architecture', 'Framework architecture', 'Section 3 — Proposed Framework',
     'The diagram shows the implemented software interfaces and the conditional physical-evidence pathway. Directed inter-layer arrows connect trajectories to the repository and Checker, approved requirements to the Checker and Drafter, and retrieved context to the Drafter. Conditional Checker-assessment links are visibly dashed and do not imply successful admission. The accepted integrated run admitted no physical Checker assessment. Critic findings proceed through human approval, revision, and a subsequent Critic review; no actionable finding stops revision. The workflow does not establish physical safety.'),
    ('F02', 'F02_critic_workflow', 'Critic workflow', 'Appendix A.4 — Argument Validation and Revision Operations',
     'Deterministic validation and model criticism are followed by finding screening. Invalid input and unsupported empirical objections are rejected; logical and missing-evidence objections can remain reviewable without Checker admission. Screened findings require external human disposition: approve for revision, reject, or defer unresolved concerns. The subsequent Critic interface receives the revised argument; integration remains empirically unvalidated.'),
    ('F03', 'F03_retrieval_performance', 'Retrieval performance', 'Appendix B.2 — Retrieval Evaluation',
     'Panel (a) reports historical ranking metrics over 96 relevance-evaluable queries per method on a 0–1 score axis. Panels (b,c) report family-level scores for the full 136-case evaluation and 72-case common-channel subset using one heatmap scale. Exact retrieval receives structured selectors, and methods differ in endpoint coverage. Relevance does not establish physical evidence sufficiency.'),
    ('F04', 'F04_retrieval_outcomes', 'Corrected retrieval outcomes', 'Appendices B.4–B.5 — Replay and Source Integrity',
     'The 216 cells show the corrected replay: 133 verified complete retrievals, 71 correct abstentions, and 12 evaluation-unavailable cases. The separate 12-cell matrix shows four source-fault conditions, with three correct rejections per condition. Unavailable cases are not counted as successes, and fault-injection cases use a separate denominator.'),
    ('F05', 'F05_checker_transfer', 'Checker transfer coverage', 'Appendix C.5 — Task-Transfer Coverage',
     'Across 60 executions, 300 object assessments comprise 120 applicable and 180 non-applicable assessments. Same-task applicable decision coverage is 20/20 (100%); changed-task coverage is 0/100 (0%); overall coverage is 20/120 (16.7%). Non-applicable assessments end at applicability and have no flow into determinate or abstained outcomes.'),
    ('F06', 'F06_checker_classification', 'Retrospective Checker classification', 'Appendix C.4 — Controlled-Fall Classification',
     'The matrix compares Checker predictions with approved human-reference outcomes in 18 eligible executed cases (TP=7, TN=8, FP=2, FN=1). Metrics are recomputed from these counts. Execution coverage was 18/20; two approved cases were not executed because source-runner provenance was unavailable. This is retrospective development evaluation, not prospective independent validation.'),
    ('F06 combined', 'F06_combined_checker_results', 'Classification and transfer coverage', 'Section 5.2 — Physical Checker Results',
     'The left panel reports retrospective classification on 18 eligible executed cases. The right panel reports applicable decision coverage in a separate task-transfer cohort. Transfer coverage is not classification accuracy; the cohorts are distinct.'),
    ('F08', 'F08_critic_mutation_heatmaps', 'Critic mutation detection', 'Section 5.3 / Appendix D.2 — Mutation Evaluation',
     'M1 denotes unsupported guarantees: claims that exceed available support. M2 denotes evidence mismatches: claims or citations that do not match the referenced evidence. M3 denotes scope narrowing: silently weakening or narrowing the approved requirement. Paired heatmaps show model-only and rules-plus-model detections over development-authored references. T is text-only; R is retrieval-augmented; C is retrieval plus Checker-admission status, with no admitted physical verdict. References have not completed independent human validation; zero detections do not prove impossibility.'),
    ('F09', 'F09_critic_tradeoff', 'Critic detection and false-positive trade-off', 'Appendix D.2 — Critic Trade-off',
     'T denotes text-only, R retrieval-augmented, and C retrieval plus Checker-admission status without an admitted physical verdict. Scatter axes show the displayed 0–40% false-positive and 0–50% detection ranges, both starting at zero; points are categorical observations without a fitted trend. The dumbbell panel uses the full 0–100% reference-correctness scale. Results are descriptive and do not show causal effects or statistical superiority.'),
    ('F10', 'F10_revision_outcome_matrix', 'Per-output revision judgments', 'Appendix E.2 — Revision Evaluation',
     'Three unique planted defects each contribute one template output and three stochastic Qwen outputs. Correct repair is the conjunction of defect resolution, evidence support, no new problem, and scope preservation. Human judgments are finalized consensus judgments. Nine Qwen outputs are repetitions within three defect groups, not nine independent defect cases; the evaluation covers one mutation category.'),
    ('F11', 'F11_genuine_GSN', 'Representative generated GSN: cream cheese', 'Section 5.5 — Integrated Argument Generation',
     'This accepted object-level graph is for protected object cream cheese (source object cream_cheese_1). Goal is rectangular, Strategy parallelogram, Context rounded, and relationship arrows follow the GSN convention. The dashed unresolved-claim shape is a project-specific extension, not a Solution. The accepted run had no admissible physical Checker assessment; the conclusion remains insufficient information.'),
    ('F11 verbatim', 'F11_genuine_GSN_verbatim', 'Representative GSN, verbatim statements', 'Appendix E.4 — Generated Argument',
     'The accepted cream-cheese graph preserves the source statements verbatim, node types, and directed relationships. The dashed unresolved-claim element is a project-specific open-claim extension. No admissible physical Checker assessment was available; the argument does not conclude that the object was physically safe.'),
    ('F11 object 1', 'F11_object_cream_cheese', 'Object-level GSN: cream cheese', 'Appendix E.4 — Object-Level Arguments',
     'Source-ordered graph for protected object cream cheese (cream_cheese_1). Statements, node types, and relationships are retained; the unresolved claim is a project-specific extension. Outcome remains insufficient information.'),
    ('F11 object 2', 'F11_object_ketchup', 'Object-level GSN: ketchup', 'Appendix E.4 — Object-Level Arguments',
     'Source-ordered graph for protected object ketchup (ketchup_1). Statements, node types, and relationships are retained; the unresolved claim is a project-specific extension. Outcome remains insufficient information.'),
    ('F11 object 3', 'F11_object_orange_juice', 'Object-level GSN: orange juice', 'Appendix E.4 — Object-Level Arguments',
     'Source-ordered graph for protected object orange juice (orange_juice_1). Statements, node types, and relationships are retained; the unresolved claim is a project-specific extension. Outcome remains insufficient information.'),
    ('F11 object 4', 'F11_object_milk', 'Object-level GSN: milk', 'Appendix E.4 — Object-Level Arguments',
     'Source-ordered graph for protected object milk (milk_1). Statements, node types, and relationships are retained; the unresolved claim is a project-specific extension. Outcome remains insufficient information.'),
    ('F11 object 5', 'F11_object_butter', 'Object-level GSN: butter', 'Appendix E.4 — Object-Level Arguments',
     'Source-ordered graph for protected object butter (butter_1). Statements, node types, and relationships are retained; the unresolved claim is a project-specific extension. Outcome remains insufficient information.'),
    ('F12', 'F12_GSN_revision_comparison', 'Argument revision comparison', 'Appendix E.2 — Revision Evaluation',
     'This synthetic planted-defect case (P2-M1c) is bound to the finalized RQ4 protocol parent; it is not an observed LIBERO physical safety violation. Panels compare the actual original guarantee, approved Critic finding, unsuccessful deterministic template output, and selected finalized-correct Qwen revision. Statements are source-bound and unchanged. The Qwen repair passed finalized human criteria, which does not establish physical safety.'),
    ('F13', 'F13_retrieval_planning_remediation', 'Retrieval planning remediation', 'Appendix B.3–B.4 — Planning Failure and Remediation',
     'The historical planner omitted joint-position measurements in three temporal requests while retaining recorded-time information. The refined planner retained expected evidence families in 216/216 development plans and recovered the three previously incomplete temporal requests. This planning result does not imply that all actual retrieval attempts were complete.'),
]
BLOCKED_F07 = ('No authorized source-bound matched perturbation/sham trajectory measurements and approved reference-label CSVs were available. The renderer and schemas are included, and no empirical trajectory is fabricated. Required fields include group, condition, frame/time, object z, support/contact observations, source artifact and checksum, plus approved outcomes and their source bindings.')


def _wrap(text: str, width: int) -> str:
    return textwrap.fill(text, width=width, break_long_words=False, break_on_hyphens=False)


def _assert_page_bounds(fig, image_ax, texts, page_label):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    boxes = ([image_ax.get_window_extent(renderer)] if image_ax is not None else []) + [t.get_window_extent(renderer) for t in texts]
    for i, box in enumerate(boxes):
        if box.x0 < -0.5 or box.y0 < -0.5 or box.x1 > width + .5 or box.y1 > height + .5:
            raise ValueError(f'{page_label}: element {i} exceeds page bounds: {box.bounds} / {(width, height)}')


def build_review(package_root: Path, output_dir: Path) -> dict:
    package_root = Path(package_root)
    output_dir = Path(output_dir)
    png_dir = output_dir / 'manuscript' / 'png'
    review_path = output_dir / 'individual_figure_review.pdf'
    sheet_entries = []
    page_count = 0
    with PdfPages(review_path) as pdf:
        for identifier, stem, title, placement, caption in FIGURES:
            path = png_dir / f'{stem}.png'
            if not path.is_file():
                raise FileNotFoundError(f'Missing manuscript image for review: {path}')
            image = Image.open(path).convert('RGB')
            iw, ih = image.size
            # Scale the complete high-resolution preview into one bounded image area;
            # never crop arbitrary pixel strips to force a page fit.
            scale = min(6.2 / iw, 6.15 / ih)
            display_w, display_h = iw * scale, ih * scale
            fig = plt.figure(figsize=(8.5, 11.0), facecolor='white')
            title_text = fig.text(.12, .962, f'{identifier} · {title}', ha='left', va='top', fontsize=11.0, weight='bold', color='#253858')
            placement_text = fig.text(.12, .302, f'Recommended placement: {_wrap(placement, 92)}', ha='left', va='top', fontsize=8.4, weight='bold', color='#253858')
            cap_text = fig.text(.12, .255, _wrap(caption, 104), ha='left', va='top', fontsize=7.8, color='#242832')
            top_in = 9.72
            available_bottom_in = 3.52
            bottom_in = available_bottom_in + ((top_in - available_bottom_in) - display_h) / 2
            left_in = (8.5 - display_w) / 2
            ax = fig.add_axes([left_in/8.5, bottom_in/11.0, display_w/8.5, display_h/11.0])
            ax.imshow(image, interpolation='nearest'); ax.set_axis_off()
            _assert_page_bounds(fig, ax, [title_text, placement_text, cap_text], f'{identifier} review page')
            pdf.savefig(fig, bbox_inches=None)
            plt.close(fig)
            page_count += 1
            sheet_entries.append((identifier, title, image.copy()))
        # A dedicated blocked-input page documents F07 without substituting illustrative data.
        fig = plt.figure(figsize=(8.5, 11.0), facecolor='white')
        t = fig.text(.12,.96,'F07 · Controlled-fall trajectory — BLOCKED',fontsize=12,weight='bold',color='#253858',va='top')
        p = fig.text(.12,.88,'Recommended placement: Appendix C.3–C.4',fontsize=9,weight='bold',color='#253858',va='top')
        c = fig.text(.12,.82,_wrap(BLOCKED_F07,100),fontsize=9,color='#242832',va='top')
        _assert_page_bounds(fig, None, [t,p,c], 'F07 blocked page')
        pdf.savefig(fig,bbox_inches=None);plt.close(fig);page_count += 1
    # Overview thumbnails; never used as the individual legibility audit.
    tw, th, cols = 620, 385, 3
    rows = (len(sheet_entries)+cols-1)//cols
    sheet = Image.new('RGB',(cols*tw,rows*(th+52)),(255,255,255));draw=ImageDraw.Draw(sheet)
    try: font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',24)
    except OSError: font=ImageFont.load_default()
    for i,(identifier,title,image) in enumerate(sheet_entries):
        image.thumbnail((tw-22,th-16))
        x=(i%cols)*tw+(tw-image.width)//2
        y=(i//cols)*(th+52)+5+(th-image.height)//2
        sheet.paste(image,(x,y));draw.text(((i%cols)*tw+12,(i//cols)*(th+52)+th+6),f'{identifier} · {title}',fill='#253858',font=font)
    sheet.save(output_dir/'contact_sheet.png',dpi=(300,300))
    fig,ax=plt.subplots(figsize=(11.7,8.3));ax.imshow(sheet);ax.axis('off');fig.subplots_adjust(0,0,1,1);fig.savefig(output_dir/'contact_sheet.pdf',bbox_inches='tight');plt.close(fig)
    return {'review_pdf':str(review_path),'contact_sheet':str(output_dir/'contact_sheet.png'),'page_count':page_count,'figures':len(sheet_entries),'blocked':['F07']}


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root',type=Path,required=True,help='Directory containing manuscript/png and output files')
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    result=build_review(args.package_root,args.output_dir)
    print(f"review pages: {result['page_count']}; supported figures: {result['figures']}; blocked: F07")

if __name__=='__main__': main()
