"""Calibrate the relative "related" criterion (z-score / margin over the CV's other lines).

E5 cosines crowd into a narrow band, so an absolute threshold lets unrelated lines through
(contact lines, referees, addresses). This sweeps related_min_z and related_margin on the
calibration cases only, picks one setting per matcher, then reports it once on held-out cases.

Metrics per setting:
  macroF1            three-way outcome agreement with gold
  relatedHit         among items whose evidence comes from retrieval only (evidenceKind=related),
                     the share whose cited line is a gold evidence line (any gold outcome)
  relatedCount       how many such items there are (lower is not better by itself)

Selection: highest calibration macro-F1; ties (within 0.005) go to the less restrictive setting.

python scripts/bench/calibrate_relative.py --model-path C:/cvision-bench/models/multilingual-e5-small \
  --calibrate benchmark/data/dev.cases.json:benchmark/data/dev.silver.gold.json \
  --calibrate benchmark/drafts/dev-batch2.cases.json:benchmark/drafts/dev-batch2.silver.gold.json \
  --holdout benchmark/drafts/dev-batch3.cases.json:benchmark/drafts/dev-batch3.silver.gold.json \
  --output benchmark/reports/relative-calibration.json --markdown benchmark/reports/relative-calibration.md
"""
import argparse
import itertools
import json
from pathlib import Path

from common import configure_stdout, line_of_quote, load_cases
from evaluate import MATCHERS, classification

Z_GRID = (None, .5, 1., 1.25, 1.5, 1.75, 2., 2.5)
MARGIN_GRID = (None, .005, .01, .02, .03)


class CachedEncoder:
    """Same similarities for every grid point; E5 runs once per case."""
    def __init__(self, encoder):
        self.encoder, self.cache = encoder, {}

    def chunks(self, text):
        return self.encoder.chunks(text)

    def similarities(self, queries, passages):
        key = (tuple(queries), tuple(passages))
        if key not in self.cache:
            self.cache[key] = self.encoder.similarities(queries, passages)
        return self.cache[key]


def load(spec: str):
    cases_path, gold_path = spec.split(':', 1) if spec.count(':') == 1 else spec.rsplit(':', 1)
    _, cases = load_cases(Path(cases_path))
    gold = json.loads(Path(gold_path).read_text(encoding='utf-8'))['items']
    return cases, gold


def run(matcher, cases, gold):
    pairs, related, related_ok = [], 0, 0
    for case in cases:
        output = matcher.match(case.cv, case.jd)
        for (key, _, _), result in zip(case.items(), output.requirements):
            truth = gold[key]
            pairs.append((truth['outcome'], result.outcome))
            if result.evidence_kind == 'related':
                related += 1
                lines = {line_of_quote(case.lines, c.source_id, c.quote) for c in result.evidence}
                related_ok += bool(lines & set(truth['evidence']))
    report = classification(pairs)
    return {'macroF1': report['macroF1'], 'accuracy': report['accuracy'], 'falseMetRate': report['falseMetRate'],
            'notEvidencedRecall': report['perClass']['not_evidenced']['recall'],
            'partialPrecision': report['perClass']['partial']['precision'],
            'relatedCount': related, 'relatedHit': related_ok / related if related else None}


def restrictiveness(setting):
    z, margin = setting
    return (z or 0) + 50 * (margin or 0)


def calibrate(encoder, calibration, holdout, matchers):
    report = {}
    for name in matchers:
        grid = []
        for z, margin in itertools.product(Z_GRID, MARGIN_GRID):
            matcher = MATCHERS[name](encoder, related_min_z=z, related_margin=margin)
            grid.append({'z': z, 'margin': margin, 'calibration': run(matcher, *calibration)})
        top = max(g['calibration']['macroF1'] for g in grid)
        chosen = min((g for g in grid if g['calibration']['macroF1'] >= top - .005),
                     key=lambda g: restrictiveness((g['z'], g['margin'])))
        baseline = next(g for g in grid if g['z'] is None and g['margin'] is None)
        for g in (baseline, chosen):
            g['holdout'] = run(MATCHERS[name](encoder, related_min_z=g['z'], related_margin=g['margin']), *holdout)
        report[name] = {'grid': grid, 'baseline': baseline, 'chosen': chosen}
    return report


def markdown(report, labels) -> str:
    def f(x):
        return '–' if x is None else f'{x:.3f}'

    def setting(g):
        return 'tắt' if g['z'] is None and g['margin'] is None else f"z≥{g['z']}, margin≥{g['margin']}"
    rows = ['## Hiệu chỉnh điều kiện "liên quan" tương đối', '',
            f"Hiệu chỉnh: {labels['calibration']}. Giữ riêng: {labels['holdout']}. Nhãn **silver** (LLM), không phải gold.", '',
            '| Matcher | Thiết lập | Tập | Macro-F1 | Recall not_evidenced | Precision partial | Item "related" | Related đúng |',
            '|---|---|---|---|---|---|---|---|']
    for name, r in report.items():
        for label, g in (('baseline', r['baseline']), ('chọn', r['chosen'])):
            for split in ('calibration', 'holdout'):
                m = g[split]
                rows.append(f"| {name} | {label}: {setting(g)} | {'hiệu chỉnh' if split == 'calibration' else 'giữ riêng'} "
                            f"| {f(m['macroF1'])} | {f(m['notEvidencedRecall'])} | {f(m['partialPrecision'])} "
                            f"| {m['relatedCount']} | {f(m['relatedHit'])} |")
    rows += ['', 'Item "related": số yêu cầu chỉ có đoạn gần nghĩa do E5 chọn (không qua luật). '
             '"Related đúng": tỷ lệ trong số đó có dòng được chọn là dòng dẫn chứng gold (bất kể nhãn gold).']
    return '\n'.join(rows) + '\n'


if __name__ == '__main__':
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--model-path', required=True)
    parser.add_argument('--calibrate', action='append', required=True, help='cases.json:gold.json, repeatable')
    parser.add_argument('--holdout', action='append', required=True, help='cases.json:gold.json, repeatable')
    parser.add_argument('--matchers', default='matcher-v3,matcher-v3.1')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--markdown', type=Path)
    args = parser.parse_args()
    from app.services.e5_encoder import E5Encoder

    def merge(specs):
        cases, gold = [], {}
        for spec in specs:
            c, g = load(spec)
            cases += c
            gold.update(g)
        return cases, gold
    calibration, holdout = merge(args.calibrate), merge(args.holdout)
    encoder = CachedEncoder(E5Encoder(args.model_path))
    report = calibrate(encoder, calibration, holdout, args.matchers.split(','))
    labels = {'calibration': ', '.join(Path(s.split(':')[0]).name for s in args.calibrate) + f' ({len(calibration[0])} CV)',
              'holdout': ', '.join(Path(s.split(':')[0]).name for s in args.holdout) + f' ({len(holdout[0])} CV)'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({'labels': labels, 'zGrid': Z_GRID, 'marginGrid': MARGIN_GRID, 'matchers': report},
                                      indent=2, ensure_ascii=False), encoding='utf-8')
    text = markdown(report, labels)
    if args.markdown:
        args.markdown.write_text(text, encoding='utf-8')
    print(text)
