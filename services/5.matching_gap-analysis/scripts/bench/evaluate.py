"""Compare matching systems on a gold-labeled benchmark split.

Task A (outcome): met / partial / not_evidenced per (CV, JD requirement).
Task B (retrieval): rank CV lines for each requirement whose gold has evidence.

python scripts/bench/evaluate.py --cases benchmark/data/dev.cases.json --gold benchmark/data/dev.gold.json \
  --model-path .local/models/multilingual-e5-small [--model ft=.local/models/e5-ft] \
  [--predictions gemini=benchmark/predictions/dev.gemini.jsonl] [--rules-only] \
  --output benchmark/reports/dev.eval.json --markdown benchmark/reports/dev.eval.md
"""
import argparse
import json
import math
import random
import re
import time
from collections import Counter
from pathlib import Path

from common import (OUTCOMES, RulesOnlyEncoder, configure_stdout, line_of_quote, load_cases, sha256,
                    view_outcome)
from app.services.baseline_matcher import JdMatcher as MatcherV2
from app.services.jd_matcher import JdMatcher as MatcherV3, SCORE_VERSION
from app.services.jd_matcher_v31 import JdMatcher as MatcherV31
from app.services.text_rules import contains, denied, normalized

OUTCOME_SYSTEMS = ('keyword', 'matcher-v2', 'matcher-v3', 'matcher-v3.0.2', 'matcher-v3.1')
RUNTIME_MARGIN = .02  # app.core.runtime_config jd_related_margin


def matcher_v302(encoder, **relative):
    """matcher-v3 as the runtime serves it: rubric v3.0.2 with the calibrated related margin."""
    return MatcherV3(encoder, **{'related_margin': RUNTIME_MARGIN, **relative})


# matcher-v3 keeps the margin off so earlier reports stay comparable.
MATCHERS = {'matcher-v2': MatcherV2, 'matcher-v3': MatcherV3, 'matcher-v3.0.2': matcher_v302, 'matcher-v3.1': MatcherV31}
RETRIEVAL_SYSTEMS = ('bm25', 'e5', 'hybrid')
RRF_K = 60


# ---------- systems ----------

def keyword_system(case):
    """Lexical floor: skill terms in non-negated lines; AND/OR read literally."""
    usable = [(line_id, text) for line_id, _, text in case.lines if not denied(text)]
    result = {}
    for key, _, description in case.items():
        terms = list(dict.fromkeys(normalized(s) for s in case.jd.skills if contains(description, s)))
        hits = {term: [i for i, text in usable if contains(text, term)] for term in terms}
        found = [term for term in terms if hits[term]]
        is_or = bool(re.search(r'\b(or|hoặc)\b', normalized(description)))
        met = bool(terms) and (bool(found) if is_or else len(found) == len(terms))
        outcome = 'met' if met else 'partial' if found else 'not_evidenced'
        result[key] = {'outcome': outcome, 'evidence': list(dict.fromkeys(i for t in found for i in hits[t]))}
    return result


def matcher_system(matcher):
    def run(case):
        output = matcher.match(case.cv, case.jd)
        if len(output.requirements) != len(case.jd.requirements):
            raise ValueError(f'Matcher dropped requirements in {case.id}')
        result = {}
        for (key, _, _), requirement in zip(case.items(), output.requirements):
            lines = [line_of_quote(case.lines, c.source_id, c.quote) for c in requirement.evidence]
            result[key] = {'outcome': requirement.outcome, 'evidence': [l for l in lines if l],
                           'invalidCitations': lines.count(None)}
        return result
    return run


class BM25:
    def __init__(self, cases, k1=1.5, b=0.75):
        documents = [self.tokens(text) for case in cases for _, _, text in case.lines]
        self.k1, self.b = k1, b
        self.average = sum(map(len, documents)) / len(documents)
        frequency = Counter(token for doc in documents for token in set(doc))
        self.idf = {t: math.log(1 + (len(documents) - f + .5) / (f + .5)) for t, f in frequency.items()}

    @staticmethod
    def tokens(text):
        return re.findall(r'[\w+#.]+', normalized(text))

    def scores(self, query, texts):
        terms = self.tokens(query)
        result = []
        for text in texts:
            tokens = self.tokens(text)
            counts = Counter(tokens)
            norm = self.k1 * (1 - self.b + self.b * len(tokens) / self.average)
            result.append(sum(self.idf.get(t, 0) * counts[t] * (self.k1 + 1) / (counts[t] + norm) for t in terms))
        return result


def rrf(*score_lists, k=RRF_K):
    """Reciprocal Rank Fusion: sum of 1/(k + rank); robust to BM25/cosine scale mismatch."""
    fused = [0.] * len(score_lists[0])
    for scores in score_lists:
        order = sorted(range(len(scores)), key=lambda i: -scores[i])  # stable: ties keep CV order
        for rank, i in enumerate(order, 1):
            fused[i] += 1 / (k + rank)
    return fused


# ---------- metrics ----------

def classification(pairs):
    matrix = Counter(f'{g}->{p}' for g, p in pairs)
    per_class = {}
    for label in OUTCOMES:
        tp = matrix[f'{label}->{label}']
        fp = sum(matrix[f'{o}->{label}'] for o in OUTCOMES if o != label)
        fn = sum(matrix[f'{label}->{o}'] for o in OUTCOMES if o != label)
        per_class[label] = {'precision': tp / (tp + fp) if tp + fp else None,
                            'recall': tp / (tp + fn) if tp + fn else None,
                            'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0., 'support': tp + fn}
    n = len(pairs)
    observed = sum(g == p for g, p in pairs) / n if n else 0.
    gold, pred = Counter(g for g, _ in pairs), Counter(p for _, p in pairs)
    expected = sum(gold[k] * pred[k] for k in OUTCOMES) / (n * n) if n else 0.
    predicted_met = pred['met']
    return {'n': n, 'accuracy': observed, 'macroF1': sum(c['f1'] for c in per_class.values()) / 3,
            'cohenKappa': 1. if expected == 1 else (observed - expected) / (1 - expected),
            'falseMetRate': (predicted_met - matrix['met->met']) / predicted_met if predicted_met else None,
            'perClass': per_class, 'confusion': dict(matrix)}


def macro_f1(pairs):
    return classification(pairs)['macroF1'] if pairs else 0.


def bootstrap(per_case: dict, reference: dict | None, resamples: int, seed: int):
    """Case-level (cluster) bootstrap: requirements of one CV are not independent."""
    ids = sorted(per_case)
    rng = random.Random(seed)
    values, differences = [], []
    for _ in range(resamples):
        sample = [rng.choice(ids) for _ in ids]
        value = macro_f1([p for i in sample for p in per_case[i]])
        values.append(value)
        if reference is not None:
            differences.append(value - macro_f1([p for i in sample for p in reference[i]]))

    def interval(xs):
        xs = sorted(xs)
        return [xs[int(.025 * (len(xs) - 1))], xs[int(.975 * (len(xs) - 1))]]
    result = {'macroF1CI95': interval(values)}
    if reference is not None:
        result['deltaVsReference'] = {'ci95': interval(differences),
                                      'shareNotBetter': sum(d <= 0 for d in differences) / len(differences)}
    return result


def retrieval(ranks):
    n = len(ranks)
    return {'n': n, 'recallAt1': sum(r == 1 for r in ranks) / n if n else None,
            'recallAt3': sum(r <= 3 for r in ranks) / n if n else None,
            'mrr': sum(1 / r for r in ranks) / n if n else None}


# ---------- runner ----------

def evaluate(cases, gold_items, systems, encoders, predictions=None, view='lenient',
             reference=None, resamples=1000, seed=13):
    predictions = predictions or {}
    gold = {key: {'outcome': view_outcome(label, view), 'evidence': label['evidence']}
            for key, label in gold_items.items()}
    meta = {key: (case.language, case.domain, case.origin, case.conditions[index])
            for case in cases for key, index, _ in case.items()}
    unknown = set(gold) - set(meta)
    if unknown:
        raise ValueError(f'Gold items not in cases: {sorted(unknown)[:5]}')
    runners = {}
    for name in systems:
        if name == 'keyword':
            runners[name] = keyword_system
        elif name in MATCHERS:
            for encoder_name, encoder in encoders.items():
                runners[f'{name}@{encoder_name}'] = matcher_system(MATCHERS[name](encoder))
    outcome_reports, raw = {}, {}
    for name, runner in runners.items():
        decided, latency = {}, []
        for case in cases:
            started = time.perf_counter()
            decided.update(runner(case))
            latency.append(time.perf_counter() - started)
        raw[name] = (decided, latency)
    for name, records in predictions.items():
        missing = set(gold) - set(records)
        if missing:
            raise ValueError(f'{name}: predictions missing {len(missing)} gold items')
        raw[name] = (records, None)
    per_case_all = {}
    for name, (decided, latency) in raw.items():
        keys = [k for k in gold]
        per_case = {}
        for key in keys:
            per_case.setdefault(key.rsplit(':', 1)[0], []).append((gold[key]['outcome'], decided[key]['outcome']))
        per_case_all[name] = per_case
        both = [k for k in keys if gold[k]['outcome'] != 'not_evidenced' and decided[k]['outcome'] != 'not_evidenced']
        groups = {}
        for dimension, position in (('language', 0), ('domain', 1), ('origin', 2), ('condition', 3)):
            buckets = {}
            for key in keys:
                buckets.setdefault(meta[key][position], []).append((gold[key]['outcome'], decided[key]['outcome']))
            groups[dimension] = {value: {'n': len(p), 'accuracy': sum(g == q for g, q in p) / len(p),
                                         'macroF1': macro_f1(p)} for value, p in sorted(buckets.items())}
        outcome_reports[name] = {
            **classification([(gold[k]['outcome'], decided[k]['outcome']) for k in keys]),
            'evidenceHitRate': (sum(bool(set(decided[k]['evidence']) & set(gold[k]['evidence'])) for k in both)
                                / len(both)) if both else None,
            'invalidCitations': sum(decided[k].get('invalidCitations', 0) for k in keys),
            'groups': groups,
            'latencySeconds': None if latency is None else {
                'meanPerCase': sum(latency) / len(latency), 'p95PerCase': sorted(latency)[int(.95 * (len(latency) - 1))]}}
    if reference and reference not in per_case_all:
        raise ValueError(f'Reference system {reference} was not run')
    for name in outcome_reports:
        outcome_reports[name].update(bootstrap(per_case_all[name],
            per_case_all[reference] if reference and name != reference else None, resamples, seed))
    retrieval_reports = {}
    scorers = {}
    bm25 = BM25(cases)
    if 'bm25' in systems:
        scorers['bm25'] = bm25.scores
    dense = {name: (lambda query, texts, e=encoder: [float(s) for s in e.similarities([query], texts)[0]])
             for name, encoder in encoders.items() if not isinstance(encoder, RulesOnlyEncoder)}
    for encoder_name, scorer in dense.items():
        if 'e5' in systems:
            scorers[f'e5@{encoder_name}'] = scorer
        if 'hybrid' in systems:
            scorers[f'hybrid@{encoder_name}'] = (lambda query, texts, d=scorer:
                                                 rrf(bm25.scores(query, texts), d(query, texts)))
    for name, scorer in scorers.items():
        ranks = []
        for case in cases:
            ids, texts = [l[0] for l in case.lines], [l[2] for l in case.lines]
            for key, _, description in case.items():
                if key in gold and gold[key]['evidence'] and gold[key]['outcome'] != 'not_evidenced':
                    scores = scorer(description, texts)
                    order = sorted(range(len(ids)), key=lambda i: -scores[i])  # stable: ties keep CV order
                    ranks.append(next(r for r, i in enumerate(order, 1) if ids[i] in gold[key]['evidence']))
        retrieval_reports[name] = retrieval(ranks)
    distribution = Counter(g['outcome'] for g in gold.values())
    return {'view': view, 'rubric': SCORE_VERSION, 'items': len(gold), 'cases': len(cases),
            'goldDistribution': dict(distribution), 'reference': reference,
            'bootstrap': {'resamples': resamples, 'seed': seed, 'unit': 'case'},
            'outcome': outcome_reports, 'retrieval': retrieval_reports}


def markdown(report) -> str:
    def f(x):
        return '–' if x is None else f'{x:.3f}'
    rows = [f'## Kết quả ({report["view"]}, {report["items"]} yêu cầu / {report["cases"]} CV)', '',
            f'Phân bố gold: {report["goldDistribution"]}', '',
            *(['> **Nhãn silver do LLM gán, chưa có người duyệt.** Chỉ dùng để chạy thử quy trình; '
               'không báo cáo như kết quả chính thức.', ''] if report.get('goldProtocol') == 'llm-silver' else []),
            '| Hệ | Acc | Macro-F1 [CI95] | κ | P(met) | R(met) | False-met | Evidence hit | Δ vs ref [CI95] | ms/CV |',
            '|---|---|---|---|---|---|---|---|---|---|']
    for name, r in report['outcome'].items():
        met = r['perClass']['met']
        delta = r.get('deltaVsReference')
        low, high = delta['ci95'] if delta else (0, 0)
        shown = 'ref' if name == report['reference'] else '–' if delta is None else f'{low:+.3f}…{high:+.3f}'
        rows.append(f'| {name} | {f(r["accuracy"])} | {f(r["macroF1"])} [{f(r["macroF1CI95"][0])}, {f(r["macroF1CI95"][1])}] '
                    f'| {f(r["cohenKappa"])} | {f(met["precision"])} | {f(met["recall"])} | {f(r["falseMetRate"])} '
                    f'| {f(r["evidenceHitRate"])} | {shown} '
                    f'| {"–" if r["latencySeconds"] is None else round(1000 * r["latencySeconds"]["meanPerCase"])} |')
    if report['retrieval']:
        rows += ['', '| Truy xuất | n | Recall@1 | Recall@3 | MRR |', '|---|---|---|---|---|']
        for name, r in report['retrieval'].items():
            rows.append(f'| {name} | {r["n"]} | {f(r["recallAt1"])} | {f(r["recallAt3"])} | {f(r["mrr"])} |')
    return '\n'.join(rows) + '\n'


def load_predictions(spec: str):
    name, _, path = spec.partition('=')
    records = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line.strip():
            record = json.loads(line)
            if record.get('outcome') not in OUTCOMES:
                raise ValueError(f'{name}: invalid outcome for {record.get("item")}')
            records[record['item']] = {'outcome': record['outcome'], 'evidence': record.get('evidence', [])}
    return name, records


if __name__ == '__main__':
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--gold', type=Path, required=True)
    parser.add_argument('--systems', default='keyword,matcher-v2,matcher-v3,matcher-v3.0.2,matcher-v3.1,bm25,e5,hybrid')
    parser.add_argument('--model-path', help='Pinned runtime E5 artifact (checksum-verified), named e5-base')
    parser.add_argument('--model', action='append', default=[], help='name=path of another SentenceTransformer (e.g. fine-tuned)')
    parser.add_argument('--predictions', action='append', default=[], help='name=path.jsonl from an external system')
    parser.add_argument('--rules-only', action='store_true',
                        help='Add matcher-*@rules (no E5): same met decisions as runtime, no cosine partials')
    parser.add_argument('--view', choices=('lenient', 'strict'), default='lenient')
    parser.add_argument('--reference', default='matcher-v3@e5-base')
    parser.add_argument('--resamples', type=int, default=1000)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--markdown', type=Path)
    args = parser.parse_args()
    dataset, cases = load_cases(args.cases)
    gold = json.loads(args.gold.read_text(encoding='utf-8'))
    if gold['casesSha256'] != sha256(args.cases):
        raise SystemExit('Gold was built from a different cases file; rebuild it with agreement.py')
    systems = args.systems.split(',')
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
    if not encoders and any(s in systems for s in (*MATCHERS, 'e5', 'hybrid')):
        raise SystemExit('matcher-*/e5/hybrid need --model-path, --model or --rules-only')
    predictions = dict(load_predictions(spec) for spec in args.predictions)
    reference = args.reference if args.reference in {f'matcher-v3@{e}' for e in encoders} | set(predictions) else None
    report = evaluate(cases, gold['items'], systems, encoders, predictions, args.view, reference, args.resamples)
    report.update({'casesVersion': dataset['version'], 'split': dataset['split'], 'casesSha256': gold['casesSha256'],
                   'goldAnnotators': gold['annotators'], 'goldProtocol': gold.get('protocol', 'double-annotation')})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    text = markdown(report)
    if args.markdown:
        args.markdown.write_text(text, encoding='utf-8')
    print(text)
