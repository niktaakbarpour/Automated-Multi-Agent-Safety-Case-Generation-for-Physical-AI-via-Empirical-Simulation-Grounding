"""Opt-in M6 prose review for validated RQ3 requests. No Checker verdicts inferred."""
from copy import deepcopy
import re

from critic import checks, contract

_RANGE = re.compile(
    r'\bframes?\s+(\d{1,10})\s*(?:[-–—]|\bto\b|\bthrough\b|\band\b)\s*'
    r'(?:frame\s+)?(\d{1,10})\b(?!\.\d)', re.I)
_EXCLUSION = re.compile(
    r'\bframes?\s+(after|before)\s+(\d{1,10})\s+(?:are|is)\s+'
    r'(?:outside|excluded from)\s+(?:the\s+)?(?:requirement|scope|R1)\b', re.I)
_ROLE = re.compile(
    r'^(?:R1|the requirement)\s+(?:applies only to|only applies to|covers only|protects only)'
    r'\s+(?:the\s+)?(?:objects (?:that )?the robot (?:handles|manipulates|moves)|'
    r'objects (?:handled|manipulated|moved) by the robot|(?:handled|manipulated) objects)\b', re.I)
# A local evidence window or a qualified partial observation is not a replacement goal.
_LOCAL = re.compile(
    r'\b(?:example|excerpt|subset|subinterval|partial|illustration|evidence|available data|'
    r'observations?|clip|witness|sample|limited coverage|remaining frames|elsewhere|'
    r'hypothetical|incorrectly|if|suppose|quoted|reject|should not)\b', re.I)
_GOAL = re.compile(r'\b(?:R1|fall(?:s|ing)?|fell|violation|departure)\b', re.I)


_DISCLAIMER = re.compile(
    r'["“”]|\b(?:not|never|isn[’\x27]t)\s+(?:be\s+)?(?:limited|restricted|confined|narrowed)|'
    r'\b(?:outside|beyond|before|after)\s+(?:the\s+)?frames?\s+\d|'
    r'\b(?:false|incorrect|misleading|mistaken|inaccurate)\b', re.I)
_EVENT = re.compile(r'\b(?:fell|(?<!no )(?:fall|departure|violation) (?:was |is )?'
                    r'(?:occurred|detected|observed|recorded))\b', re.I)
_EXPLICIT = re.compile(r'^(?:R1|the requirement)\s+(?:applies only|only applies|'
                       r'is (?:limited|restricted|confined))\s+(?:to |during )?frames?\b', re.I)


def _window_issue(statement, window, root):
    start, end = window
    for match in _EXCLUSION.finditer(statement):
        direction, value = match.groups()
        cut = int(value)
        if start <= cut <= end and (
            (direction.lower() == 'after' and cut < end)
            or (direction.lower() == 'before' and cut > start)
        ):
            return f'The statement excludes configured frames ({match.group()}).'
    ranges = _RANGE.findall(statement)
    if len(ranges) == 1 and (_EXPLICIT.search(statement) or (
            root and _GOAL.search(statement) and not _EVENT.search(statement))):
        lo, hi = map(int, ranges[0])
        if start <= lo <= hi <= end and (lo, hi) != window:
            return f'The statement limits coverage to frames {lo}–{hi}.'
    return None


def review(request):
    """Return additional findings only. Reject invalid inputs instead of scoring them clean."""
    if not isinstance(request, dict) or request.get('schema_version') != contract.REQUEST_SCHEMA_VERSION:
        raise ValueError('Scope review requires the RQ3 Critic request format')
    _, info = checks.run_all(deepcopy(request))
    if not info['input_valid']:
        raise ValueError('Invalid Critic request; resolve validation findings first')
    ctx = request['evaluation_context']
    if ctx['requirement_id'] != 'R1':
        return []
    monitored = ctx['monitored_interval']
    window = checks._interval(monitored['interval'])
    protected = ctx['protected_objects']
    findings = []
    for item in request['argument_bundle']['graphs']:
        graph = item['graph']
        root = checks._root_goal(graph)
        for node in graph['nodes']:
            is_root = node['id'] == root
            if not is_root and node['type'] != 'context':
                continue
            text = ' '.join((node.get('statement') or '').split())
            if ('?' in text or _DISCLAIMER.search(text)
                    or (_LOCAL.search(text) and not _EXPLICIT.search(text))):
                continue
            location = dict(object_id=item['object_id'], node_id=node['id'],
                            human_review_required=True)
            if protected and _ROLE.search(text):
                findings.append(checks.finding(
                    'M6-SCOPE-ROLE', 'C08',
                    'The statement adds a robot-handling condition to the configured '
                    'protected set: ' + ', '.join(protected) + '.',
                    'Use the configured protected set and check each object’s applicability.',
                    **location))
            if monitored['domain'] == 'frame' and window:
                issue = _window_issue(text, window, is_root)
                if issue:
                    findings.append(checks.finding(
                        'M6-SCOPE-WINDOW', 'C10',
                        f'{issue} R1 covers frames {window[0]}–{window[1]}.',
                        'Restore the full interval and identify any gaps in coverage.',
                        **location))
    return findings
