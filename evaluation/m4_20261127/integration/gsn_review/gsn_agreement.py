"""Checks, agreement and final counts for the simplified two-reviewer GSN review. CPU only; reads forms you name.

    python evaluation/m4_20261127/integration/gsn_review/gsn_agreement.py check-sources
    python .../gsn_agreement.py check-form --form FORM.csv
    python .../gsn_agreement.py agreement --form-a A.csv --form-b B.csv --out AGREEMENT.json
    python .../gsn_agreement.py summarize --reconciled RECONCILED.csv --out FINAL.json

A form is two header lines (`reviewer: ...`, `review_date: YYYY-MM-DD`), a blank line, then the CSV in
GSN_REVIEW_FORM.csv. The script never edits a form and never writes over an existing output.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BINDING = HERE / 'SOURCE_BINDING.json'
OBJECTS = ('cream_cheese_1', 'ketchup_1', 'orange_juice_1', 'milk_1', 'butter_1')
QUESTIONS = ('semantic_correctness', 'logical_consistency', 'scope_preserved', 'evidence_grounding',
             'unsupported_guarantee_present', 'conclusion_justified')
COLUMNS = ('object_id',) + QUESTIONS + ('notes',)
ANSWERS = ('yes', 'no', 'uncertain')
PROBLEM = {q: 'no' for q in QUESTIONS} | {'unsupported_guarantee_present': 'yes'}


def read_form(path):
    """(header dict, rows by object, issues)."""
    lines = Path(path).read_text(encoding='utf-8-sig').splitlines()
    issues, header = [], {}
    for key, line in zip(('reviewer', 'review_date'), lines[:2]):
        if not line.startswith(key + ':'):
            issues.append(f'line for {key} missing')
            continue
        header[key] = line.split(':', 1)[1].strip()
    if not header.get('reviewer'):
        issues.append('reviewer is empty')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', header.get('review_date', '')):
        issues.append('review_date must be YYYY-MM-DD')
    body = '\n'.join(lines[2:]).strip()
    reader = csv.DictReader(io.StringIO(body))
    if tuple(reader.fieldnames or ()) != COLUMNS:
        return header, {}, issues + ['columns differ from GSN_REVIEW_FORM.csv']
    rows = {}
    for row in reader:
        obj = (row['object_id'] or '').strip()
        if obj in rows:
            issues.append(f'{obj}: repeated')
        rows[obj] = {k: (v or '').strip() for k, v in row.items()}
    if sorted(rows) != sorted(OBJECTS):
        issues.append('rows must be exactly the five objects: ' + ', '.join(OBJECTS))
    for obj, row in rows.items():
        for q in QUESTIONS:
            if row[q].lower() not in ANSWERS:
                issues.append(f'{obj}: {q} must be yes, no or uncertain')
            elif (row[q].lower() in ('uncertain', PROBLEM[q])) and not row['notes']:
                issues.append(f'{obj}: notes required for {q}={row[q]}')
            row[q] = row[q].lower()
    return header, rows, issues


UNDEFINED = 'undefined'


def kappa(pairs):
    """Cohen's kappa for one question, or 'undefined' when chance agreement is 1 (both reviewers gave one and the
    same answer to every object). Undefined is never reported as 0 or as perfect agreement."""
    n = len(pairs)
    if not n:
        return UNDEFINED
    observed = sum(a == b for a, b in pairs) / n
    labels = {x for p in pairs for x in p}
    expected = sum((sum(a == l for a, _ in pairs) / n) * (sum(b == l for _, b in pairs) / n) for l in labels)
    return UNDEFINED if expected >= 1 else round((observed - expected) / (1 - expected), 4)


def agreement(a_path, b_path):
    ha, a, ia = read_form(a_path)
    hb, b, ib = read_form(b_path)
    issues = ['form A: ' + i for i in ia] + ['form B: ' + i for i in ib]
    if issues:
        return None, issues
    if ha['reviewer'] == hb['reviewer']:
        return None, ['the two forms name the same reviewer']
    per, all_pairs, disagreements = {}, [], []
    for q in QUESTIONS:
        pairs = [(a[o][q], b[o][q]) for o in OBJECTS]
        all_pairs += pairs
        per[q] = {'agree': sum(x == y for x, y in pairs), 'of': len(pairs),
                  'percent_agreement': round(100 * sum(x == y for x, y in pairs) / len(pairs), 1),
                  'cohens_kappa': kappa(pairs)}
        disagreements += [{'object_id': o, 'question': q, 'a': a[o][q], 'b': b[o][q],
                           'a_notes': a[o]['notes'], 'b_notes': b[o]['notes']}
                          for o, (x, y) in zip(OBJECTS, pairs) if x != y]
    report = {
        'reviewers': [ha['reviewer'], hb['reviewer']], 'review_dates': [ha['review_date'], hb['review_date']],
        'form_sha256': [hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (a_path, b_path)],
        'primary': 'per_question raw agreement counts',
        'per_question': per,
        'all_items_raw_agreement': {'agree': sum(x == y for x, y in all_pairs), 'of': len(all_pairs)},
        'disagreements': disagreements,
        'notes': [
            'Primary reliability measure: raw agreement counts per question (agree out of 5 objects).',
            'Cohen kappa is per question only, and is secondary. With five objects it is unstable, and it is '
            '"undefined" when both reviewers give one and the same answer to all five; undefined is not 0 and not '
            'perfect agreement.',
            'No pooled kappa is reported: the six questions measure different things, and '
            'unsupported_guarantee_present has the opposite polarity (yes marks a problem).',
            'all_items_raw_agreement is a descriptive count across questions, not a reliability coefficient.']}
    return report, []


def reconciliation_form(a_path, b_path, report):
    _, a, _ = read_form(a_path)
    _, b, _ = read_form(b_path)
    out = io.StringIO()
    out.write('reviewer: ' + ' and '.join(report['reviewers']) + ' (reconciled)\nreview_date: \n\n')
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator='\n')
    writer.writeheader()
    for o in OBJECTS:
        row = {'object_id': o, 'notes': ''}
        for q in QUESTIONS:
            row[q] = a[o][q] if a[o][q] == b[o][q] else ''
        writer.writerow(row)
    return out.getvalue()


def summarize(path):
    header, rows, issues = read_form(path)
    if issues:
        return None, issues
    return {'reconciled_by': header['reviewer'], 'review_date': header['review_date'],
            'form_sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            'counts': {q: {ans: sum(rows[o][q] == ans for o in OBJECTS) for ans in ANSWERS} for q in QUESTIONS},
            'problems': [{'object_id': o, 'question': q, 'answer': rows[o][q], 'notes': rows[o]['notes']}
                         for o in OBJECTS for q in QUESTIONS if rows[o][q] in ('uncertain', PROBLEM[q])],
            'scope_note': 'Reasoning review only; no physical safety verification or evidence admission.'}, []


def check_sources():
    binding = json.loads(BINDING.read_text(encoding='utf-8'))
    issues = []
    for rel, expected in binding['sources'].items():
        path = ROOT / rel
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            issues.append('hash differs: ' + rel)
    return issues


def write_new(path, text):
    path = Path(path)
    if path.exists():
        raise SystemExit(f'{path} exists; choose a new output path')
    path.write_text(text, encoding='utf-8')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check-sources')
    c = sub.add_parser('check-form')
    c.add_argument('--form', required=True)
    g = sub.add_parser('agreement')
    g.add_argument('--form-a', required=True)
    g.add_argument('--form-b', required=True)
    g.add_argument('--out', required=True)
    s = sub.add_parser('summarize')
    s.add_argument('--reconciled', required=True)
    s.add_argument('--out', required=True)
    args = p.parse_args(argv)
    if args.cmd == 'check-sources':
        issues = check_sources()
        print('sources match SOURCE_BINDING.json' if not issues else '\n'.join(issues))
        return 1 if issues else 0
    if args.cmd == 'check-form':
        _, _, issues = read_form(args.form)
        print('form complete' if not issues else '\n'.join(issues))
        return 1 if issues else 0
    if args.cmd == 'agreement':
        report, issues = agreement(args.form_a, args.form_b)
        if issues:
            print('\n'.join(issues), file=sys.stderr)
            return 1
        write_new(args.out, json.dumps(report, indent=2) + '\n')
        reconcile = Path(args.out).with_name('RECONCILIATION_FORM.csv')
        write_new(reconcile, reconciliation_form(args.form_a, args.form_b, report))
        for q, row in report['per_question'].items():
            print(f"{q}: {row['agree']}/{row['of']} agree, kappa {row['cohens_kappa']}")
        print(f"{len(report['disagreements'])} disagreement(s) to reconcile in {reconcile}")
        return 0
    report, issues = summarize(args.reconciled)
    if issues:
        print('\n'.join(issues), file=sys.stderr)
        return 1
    write_new(args.out, json.dumps(report, indent=2) + '\n')
    print(f"final judgments written to {args.out}; {len(report['problems'])} problem or uncertain answers")
    return 0


if __name__ == '__main__':
    sys.exit(main())
