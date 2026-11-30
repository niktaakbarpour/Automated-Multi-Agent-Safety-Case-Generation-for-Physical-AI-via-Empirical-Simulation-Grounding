"""Generate captions, LaTeX insertion blocks, provenance copies, review PDF, and contact sheets."""
from __future__ import annotations
import argparse, json, shutil
from pathlib import Path
from .review_document import FIGURES, build_review


def latex_escape(s: str) -> str:
    replacements={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(replacements.get(ch,ch) for ch in s)


def finalize(root: Path) -> dict:
    root=Path(root)
    # Remove the old five-row panoramic GSN output; five source-ordered object figures replace it.
    stale='F11_all_object_GSNs'
    for folder in ('manuscript','presentation'):
        for sub in ('pdf','svg','png'):
            (root/folder/sub/f'{stale}.{sub}').unlink(missing_ok=True)
        for suffix in ('data.json','provenance.json'):
            (root/folder/f'{stale}.{suffix}').unlink(missing_ok=True)
    (root/'plotted_data'/f'{stale}.data.json').unlink(missing_ok=True)
    (root/'provenance'/f'{stale}.provenance.json').unlink(missing_ok=True)
    caps=['% Publication figure captions. Source detail and hashes are in provenance/.\n\n']
    blocks=['% Ready-to-copy blocks; image paths are relative to the manuscript figure directory.\n\n']
    for ident,stem,title,placement,caption in FIGURES:
        caps.append(f'\\paragraph{{{latex_escape(ident)}: {latex_escape(title)}.}} {latex_escape(caption)}\n\n')
        blocks.append(f'% Placement: {placement}. In-text: Figure~\\ref{{fig:{stem}}}.\n')
        blocks.append('\\begin{figure}[t]\n  \\centering\n')
        blocks.append(f'  \\includegraphics[width=\\linewidth]{{figures/generated/{stem}.pdf}}\n')
        blocks.append(f'  \\caption{{{latex_escape(caption)}}}\n  \\label{{fig:{stem}}}\n\\end{{figure}}\n\n')
    blocks.append('% F07 is intentionally omitted: the empirical trajectory is blocked pending authorized, source-bound measurements and approved reference labels.\n')
    (root/'figure_captions.tex').write_text(''.join(caps))
    (root/'figure_insertion_blocks.tex').write_text(''.join(blocks))
    plot_dir=root/'plotted_data';plot_dir.mkdir(exist_ok=True)
    for data in sorted((root/'manuscript').glob('*.data.json')):
        shutil.copy2(data,plot_dir/data.name)
    prov=root/'provenance';prov.mkdir(exist_ok=True)
    records=[]
    for p in sorted((root/'manuscript').glob('*.provenance.json')):
        shutil.copy2(p,prov/p.name)
        records.append(json.loads(p.read_text()))
    # Figure-generation CLI writes this aggregate for only its last selected figure; aggregate all final runs.
    output_manifest={'source_commit':'14d10980ddeef236b689370b33b0d53f4a9844f2','figures':records}
    (prov/'figure_manifest.json').write_text(json.dumps(output_manifest,indent=2,ensure_ascii=False)+'\n')
    review=build_review(root,root)
    return {'figures':len(FIGURES),'review_pages':review['page_count'],'review':review['review_pdf']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args()
    result=finalize(args.root)
    print(f"Generated review/caption assets for {result['figures']} supported figures; review pages={result['review_pages']}")
if __name__=='__main__':main()
