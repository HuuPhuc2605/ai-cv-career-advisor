"""Inter-annotator agreement (Cohen's kappa) and gold construction.

python scripts/bench/agreement.py --cases benchmark/data/dev.cases.json \
  --annotations benchmark/data/annotations/dev.A1.jsonl benchmark/data/annotations/dev.A2.jsonl \
  [--adjudication benchmark/data/annotations/dev.ADJ.jsonl] \
  --report benchmark/reports/dev.agreement.json [--gold benchmark/data/dev.gold.json]

Items where annotators disagree need an adjudication label, made with
annotate.py --annotator ADJ --only <keys printed by this script>.

Single annotator: --primary A1 makes A1 the gold source; other files (e.g. a retest
A1R on a subset) only measure intra-rater agreement, and items where they disagree
with A1 still need adjudication.

Silver: --silver takes one LLM-labeled file as gold, marked protocol llm-silver. Use it
only to exercise the pipeline before human labels exist; never report it as human gold.
"""
import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from common import OUTCOMES, configure_stdout, load_cases, read_annotations, sha256


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(first[k] * second[k] for k in OUTCOMES) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def jaccard(a, b) -> float:
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


def build(cases, annotations: dict[str, dict], adjudication: dict, primary: str | None = None):
    if primary is not None and primary not in annotations:
        raise ValueError(f'Primary annotator {primary} has no labels')
    items = {key: description for case in cases for key, _, description in case.items()}
    for name, records in [*annotations.items(), ('ADJ', adjudication)]:
        for key, record in records.items():
            if key not in items:
                raise ValueError(f'{name}: unknown item {key}')
            if record['requirement'] != items[key]:
                raise ValueError(f'{name}: requirement text changed since labeling {key}; re-label it')
    report = {'items': len(items), 'coverage': {n: len(r) for n, r in annotations.items()}, 'pairs': {}}
    for a, b in combinations(sorted(annotations), 2):
        shared = sorted(set(annotations[a]) & set(annotations[b]))
        pairs = [(annotations[a][k]['outcome'], annotations[b][k]['outcome']) for k in shared]
        both_found = [k for k in shared if 'not_evidenced' not in (annotations[a][k]['outcome'], annotations[b][k]['outcome'])]
        report['pairs'][f'{a}~{b}'] = {
            'shared': len(shared), 'cohenKappa': cohen_kappa(pairs),
            'percentAgreement': sum(x == y for x, y in pairs) / len(pairs) if pairs else None,
            'confusion': dict(Counter(f'{x}|{y}' for x, y in pairs)),
            'evidenceJaccard': (sum(jaccard(annotations[a][k]['evidence'], annotations[b][k]['evidence'])
                                    for k in both_found) / len(both_found)) if both_found else None}
    gold, disagreements, pending = {}, [], []
    for key, description in items.items():
        labels = {name: records[key] for name, records in annotations.items() if key in records}
        outcomes = {label['outcome'] for label in labels.values()}
        if key in adjudication:
            chosen = adjudication[key]
            gold[key] = {'outcome': chosen['outcome'], 'evidence': chosen['evidence'],
                         'basis': chosen.get('basis'), 'source': 'adjudication'}
        elif len(outcomes) == 1 and (primary in labels if primary else len(labels) == len(annotations)):
            outcome = outcomes.pop()
            evidence = list(dict.fromkeys(e for label in labels.values() for e in label['evidence']))
            basis = None
            if outcome == 'met':  # conservative: any annotator relying on implication marks it implied
                basis = 'implied' if any(l['basis'] == 'implied' for l in labels.values()) else 'explicit'
            gold[key] = {'outcome': outcome, 'evidence': evidence, 'basis': basis,
                         'source': 'agreement' if len(labels) > 1 else 'single'}
        else:
            pending.append(key)
        if len(outcomes) > 1:
            disagreements.append({'item': key, 'requirement': description,
                                  'labels': {n: {k: l[k] for k in ('outcome', 'evidence', 'basis', 'note')}
                                             for n, l in labels.items()}})
    report.update({'disagreements': disagreements, 'pending': pending,
                   'goldDistribution': dict(Counter(g['outcome'] for g in gold.values()))})
    return report, gold


if __name__ == '__main__':
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--annotations', type=Path, nargs='+', required=True)
    parser.add_argument('--adjudication', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--gold', type=Path)
    parser.add_argument('--allow-pending', action='store_true', help='Write gold without unresolved items')
    parser.add_argument('--primary', help='Single-annotator protocol: this annotator is the gold source')
    parser.add_argument('--silver', action='store_true', help='One LLM-labeled file as provisional gold')
    args = parser.parse_args()
    dataset, cases = load_cases(args.cases)
    annotations = {}
    for path in args.annotations:
        records = read_annotations(path)
        names = {r['annotator'] for r in records.values()}
        if len(names) != 1:
            raise SystemExit(f'{path}: expected exactly one annotator, found {sorted(names)}')
        annotations[names.pop()] = records
    if args.silver:
        if len(annotations) != 1:
            raise SystemExit('--silver takes exactly one annotation file')
        args.primary = next(iter(annotations))
    elif len(annotations) < 2:
        raise SystemExit('Need two annotators, or one plus a retest file with --primary')
    adjudication = read_annotations(args.adjudication) if args.adjudication else {}
    report, gold = build(cases, annotations, adjudication, args.primary)
    report['protocol'] = ('llm-silver' if args.silver else
                          'single-annotator-retest' if args.primary else 'double-annotation')
    report['casesSha256'] = sha256(args.cases)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    for pair, stats in report['pairs'].items():
        kappa = stats['cohenKappa']
        print(f'{pair}: shared={stats["shared"]} kappa={"n/a" if kappa is None else f"{kappa:.3f}"}')
    print(f'gold={len(gold)}/{report["items"]} pending={len(report["pending"])}')
    if report['pending']:
        print('Adjudicate with: --annotator ADJ --only ' + ','.join(report['pending']))
    if args.gold:
        if report['pending'] and not args.allow_pending:
            raise SystemExit('Gold not written: unresolved items (use --allow-pending to exclude them)')
        args.gold.parent.mkdir(parents=True, exist_ok=True)
        args.gold.write_text(json.dumps({'casesVersion': dataset['version'], 'split': dataset['split'],
            'casesSha256': report['casesSha256'], 'annotators': sorted(annotations),
            'protocol': report['protocol'], 'primary': args.primary,
            'adjudicated': bool(adjudication), 'items': gold}, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'Wrote {args.gold}')
