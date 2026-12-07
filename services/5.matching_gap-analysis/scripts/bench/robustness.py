"""Label-free metamorphic tests: perturb the CV and check how outcomes move.

Invariance (outcome should not change; reported as flip rate):
  shuffle      CV lines reordered within each source
  distractor   neutral lines (hobbies, volunteering) appended to the CV
  no-accents   Vietnamese diacritics removed from the CV (common in real CVs)
  contact      synthetic name/contact header (icon glyphs, date of birth, phone, email,
               link) prepended to the first CV source; also counts items citing it
Directional (must hold for every item):
  negate       for each item judged met, its cited lines are rewritten as negated;
               a violation is a met that still cites a negated line

These need no gold labels, so they run on dev/test cases as-is. They test stability,
not correctness: a stable wrong answer passes.

python scripts/bench/robustness.py --cases benchmark/data/dev.cases.json --rules-only \
  [--model-path .local/models/multilingual-e5-small] \
  --output benchmark/reports/dev.robustness.json --markdown benchmark/reports/dev.robustness.md
"""
import argparse
import copy
import json
import random
import unicodedata
from pathlib import Path

from common import Case, RulesOnlyEncoder, configure_stdout, load_cases
from evaluate import MATCHERS, keyword_system, matcher_system

NEUTRAL = {
    'vi': ['Sở thích: đọc sách, chạy bộ buổi sáng.', 'Tham gia câu lạc bộ tình nguyện của trường.',
           'Giải khuyến khích cuộc thi ảnh sinh viên.'],
    'en': ['Hobbies: reading and morning runs.', 'Volunteer at the university community club.',
           'Honorable mention in a student photography contest.'],
}
NEGATION = {'vi': 'Chưa từng làm: ', 'en': 'Never used: '}
INVARIANCE = ('shuffle', 'distractor', 'no-accents', 'contact')
# Synthetic only: reserved phone prefix and .invalid domain, never a real person.
CONTACT_HEADER = ['Nguyễn Văn Mẫu', '\uf073 01/01/2000 \uf095 0900000000 \uf0e0 sample@example.invalid',
                  'github.com/sample-user | linkedin.com/in/sample-user']


def strip_accents(text: str) -> str:
    text = text.replace('đ', 'd').replace('Đ', 'D')
    return ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn')


def is_vietnamese(text: str) -> bool:
    return strip_accents(text) != text


def perturb(case: Case, edit) -> Case:
    """Apply edit(sourceId, [non-empty lines]) -> [lines] to every CV source."""
    raw = copy.deepcopy(case.raw)
    if getattr(edit, 'name', None):
        raw['cv']['name'] = edit.name  # the Parser extracts the name from the same header
    for source in raw['cv']['sourceSegments']:
        lines = [line for line in source['text'].splitlines() if line.strip()]
        source['text'] = '\n'.join(edit(source['sourceId'], lines))
    return Case(raw)


def invariance_edit(kind: str, case: Case, rng: random.Random):
    if kind == 'shuffle':
        return lambda _, lines: rng.sample(lines, len(lines))
    if kind == 'distractor':
        languages = ['vi', 'en'] if case.language == 'mixed' else [case.language]
        extra = [line for language in languages for line in NEUTRAL[language]]
        return lambda _, lines: lines + extra
    if kind == 'no-accents':
        return lambda _, lines: [strip_accents(line) for line in lines]
    if kind == 'contact':
        first = case.raw['cv']['sourceSegments'][0]['sourceId']
        def edit(source_id, lines):
            return CONTACT_HEADER + lines if source_id == first else lines
        edit.name = CONTACT_HEADER[0]
        return edit
    raise ValueError(kind)


def negate_edit(line_ids: set[str]):
    def edit(source_id, lines):
        result = []
        for number, line in enumerate(lines, 1):
            if f'{source_id}#L{number}' in line_ids:
                line = NEGATION['vi' if is_vietnamese(line) else 'en'] + line
            result.append(line)
        return result
    return edit


def build_runners(systems, encoders):
    runners = {}
    for name in systems:
        if name == 'keyword':
            runners[name] = keyword_system
        elif name in MATCHERS:
            for encoder_name, encoder in encoders.items():
                runners[f'{name}@{encoder_name}'] = matcher_system(MATCHERS[name](encoder))
        else:
            raise ValueError(f'Unknown system {name}')
    return runners


def check(cases, runners, seed=13, examples=10):
    report = {}
    for name, run in runners.items():
        rng = random.Random(seed)
        base = {case.id: run(case) for case in cases}
        items = sum(len(result) for result in base.values())
        result = {'items': items, 'baseMet': sum(r['outcome'] == 'met' for b in base.values() for r in b.values())}
        for kind in INVARIANCE:
            flips, examples_seen = {'any': 0, 'gainedMet': 0, 'lostMet': 0}, []
            applicable, cited_noise = 0, 0
            for case in cases:
                if kind == 'no-accents' and not any(is_vietnamese(text) for _, _, text in case.lines):
                    continue
                changed = run(perturb(case, invariance_edit(kind, case, rng)))
                first = case.raw['cv']['sourceSegments'][0]['sourceId']
                header = {f'{first}#L{n}' for n in range(1, len(CONTACT_HEADER) + 1)}
                for key, description in ((k, d) for k, _, d in case.items()):
                    applicable += 1
                    if kind == 'contact' and header & set(changed[key]['evidence']):
                        cited_noise += 1
                    before, after = base[case.id][key]['outcome'], changed[key]['outcome']
                    if before != after:
                        flips['any'] += 1
                        flips['gainedMet'] += after == 'met'
                        flips['lostMet'] += before == 'met'
                        if len(examples_seen) < examples:
                            examples_seen.append({'item': key, 'requirement': description, 'from': before, 'to': after})
            result[kind] = {'n': applicable, 'flipRate': flips['any'] / applicable if applicable else None,
                            **flips, 'examples': examples_seen}
            if kind == 'contact':
                result[kind]['citedHeader'] = cited_noise
        violations, still_met, tested, examples_seen = 0, 0, 0, []
        for case in cases:
            for key, description in ((k, d) for k, _, d in case.items()):
                before = base[case.id][key]
                if before['outcome'] != 'met' or not before['evidence']:
                    continue
                tested += 1
                negated = set(before['evidence'])
                after = run(perturb(case, negate_edit(negated)))[key]
                if after['outcome'] == 'met':
                    still_met += 1
                    if negated & set(after['evidence']):
                        violations += 1
                        if len(examples_seen) < examples:
                            examples_seen.append({'item': key, 'requirement': description,
                                                  'negatedLines': sorted(negated)})
        result['negate'] = {'n': tested, 'violations': violations, 'stillMetViaOtherLines': still_met - violations,
                            'violationRate': violations / tested if tested else None, 'examples': examples_seen}
        report[name] = result
    return report


def markdown(report, cases_label) -> str:
    def pct(x):
        return '–' if x is None else f'{100 * x:.1f}%'
    rows = [f'## Thử độ bền ({cases_label})', '',
            '| Hệ | Item | Met gốc | Đảo dòng | Thêm dòng nhiễu | Bỏ dấu | Dòng liên hệ (trích nhầm) | Phủ định: vi phạm |',
            '|---|---|---|---|---|---|---|---|']
    for name, r in report.items():
        cell = lambda k: f'{pct(r[k]["flipRate"])} (+met {r[k]["gainedMet"]}, −met {r[k]["lostMet"]})'
        rows.append(f'| {name} | {r["items"]} | {r["baseMet"]} | {cell("shuffle")} | {cell("distractor")} '
                    f'| {cell("no-accents")} | {cell("contact")} ({r["contact"]["citedHeader"]}) '
                    f'| {r["negate"]["violations"]}/{r["negate"]["n"]} |')
    rows += ['', 'Ba cột đầu là tỷ lệ item đổi kết quả (nên gần 0). "+met"/"−met" là số item được/mất met.',
             'Dòng liên hệ: tỷ lệ đổi kết quả khi chèn tên/ngày sinh/SĐT/email/link giả lập vào đầu CV; '
             'số trong ngoặc là item trích các dòng đó làm dẫn chứng (phải bằng 0).',
             'Phủ định: số item met vẫn trích dòng đã bị phủ định (phải bằng 0).']
    for name, r in report.items():
        shown = [(k, e) for k in (*INVARIANCE, 'negate') for e in r[k]['examples']]
        if shown:
            rows += ['', f'### Ví dụ — {name}', '']
            rows += [f'- `{k}` {e["item"]}: {e["requirement"]}'
                     + (f' ({e["from"]} → {e["to"]})' if 'from' in e else f' (dòng {", ".join(e["negatedLines"])})')
                     for k, e in shown]
    return '\n'.join(rows) + '\n'


if __name__ == '__main__':
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--cases', type=Path, action='append', required=True, help='Repeatable')
    parser.add_argument('--systems', default='keyword,matcher-v2,matcher-v3,matcher-v3.0.2,matcher-v3.1')
    parser.add_argument('--model-path', help='Pinned runtime E5 artifact, named e5-base')
    parser.add_argument('--model', action='append', default=[], help='name=path of another SentenceTransformer')
    parser.add_argument('--rules-only', action='store_true', help='Run matcher-*@rules without E5')
    parser.add_argument('--seed', type=int, default=13)
    parser.add_argument('--examples', type=int, default=10)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--markdown', type=Path)
    args = parser.parse_args()
    cases = [case for path in args.cases for case in load_cases(path)[1]]
    encoders = {}
    if args.model_path:
        from app.services.e5_encoder import E5Encoder
        encoders['e5-base'] = E5Encoder(args.model_path)
    if args.model:
        from encoders import PlainEncoder
        for spec in args.model:
            name, _, path = spec.partition('=')
            encoders[name] = PlainEncoder(path)
    if args.rules_only:
        encoders['rules'] = RulesOnlyEncoder()
    systems = args.systems.split(',')
    if not encoders and any(s.startswith('matcher') for s in systems):
        raise SystemExit('matcher-* need --model-path, --model or --rules-only')
    report = check(cases, build_runners(systems, encoders), args.seed, args.examples)
    label = ', '.join(p.name for p in args.cases) + f' — {len(cases)} CV'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({'cases': [str(p) for p in args.cases], 'seed': args.seed, 'systems': report},
                                      indent=2, ensure_ascii=False), encoding='utf-8')
    text = markdown(report, label)
    if args.markdown:
        args.markdown.write_text(text, encoding='utf-8')
    print(text)
