"""Offline comparison using exactly the runtime core and pinned E5 artifact."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from collections import Counter
from pydantic import BaseModel, ConfigDict

SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE))
from app.schemas.jd_matching import Document
from app.services.jd_matcher import JdMatcher, SCORE_VERSION
from app.services.baseline_matcher import JdMatcher as Baseline
from app.services.e5_encoder import E5Encoder, MODEL_REVISION


class Case(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    family: str
    language: str
    condition: str
    cv: Document
    jd: Document
    expected: list[str]


def evaluate(dataset, encoder):
    if dataset['synthetic'] is not True:
        raise ValueError('Synthetic dataset required')
    cases = [Case.model_validate(case) for case in dataset['cases']]
    if len({case.id for case in cases}) != len(cases):
        raise ValueError('Duplicate case ID')
    report = {'datasetVersion': dataset['version'], 'humanReviewed': dataset['humanReviewed'],
              'scope': 'development regression; not held-out quality estimate',
              'modelRevision': MODEL_REVISION, 'rubric': SCORE_VERSION, 'systems': {}}
    for name, matcher in [('baseline', Baseline(encoder)), ('candidate', JdMatcher(encoder))]:
        matrix, groups, outcomes = Counter(), {}, []
        false_met = missing_met = wrong_citations = total_citations = supported = total = 0
        times = []
        for case in cases:
            started = time.perf_counter()
            result = matcher.match(case.cv, case.jd)
            times.append(time.perf_counter()-started)
            if len(result.requirements) != len(case.expected):
                raise ValueError('Expected labels must cover deduplicated requirements')
            sources = {source.source_id: source.text for source in case.cv.source_segments}
            for expected, requirement in zip(case.expected, result.requirements):
                total += 1
                supported += requirement.verification_status in ('verified', 'unverified')
                if expected not in ('met','partial','not_evidenced'):
                    raise ValueError('Invalid expected label')
                matrix[expected+'->'+requirement.outcome] += 1
                false_met += expected != 'met' and requirement.outcome == 'met'
                missing_met += expected == 'met' and requirement.outcome != 'met'
                for group in (case.language, case.condition):
                    stats = groups.setdefault(group, {'correct': 0, 'total': 0})
                    stats['total'] += 1; stats['correct'] += expected == requirement.outcome
                for citation in requirement.evidence:
                    total_citations += 1
                    wrong_citations += not citation.quote or citation.quote not in sources.get(citation.source_id, '')
            outcomes.append({'id': case.id, 'expected': case.expected,
                             'actual': [r.outcome for r in result.requirements], 'score': result.score})
        f1 = []
        for label in ('met', 'partial', 'not_evidenced'):
            tp = matrix[label+'->'+label]
            fp = sum(value for key,value in matrix.items() if key.endswith('->'+label) and not key.startswith(label+'->'))
            fn = sum(value for key,value in matrix.items() if key.startswith(label+'->') and not key.endswith('->'+label))
            f1.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
        report['systems'][name] = {'confusionMatrix': dict(matrix), 'macroF1': sum(f1)/3, 'falseMet': false_met,
            'missedMet': missing_met, 'invalidCitations': wrong_citations,
            'supportedConditions': supported, 'totalConditions': total,
            'citations': total_citations, 'groups': groups, 'cases': outcomes,
            'latencySeconds': {'mean': sum(times)/len(times), 'max': max(times)}}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path, default=SERVICE/'tests/evaluation/development.json')
    parser.add_argument('--model-path', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw = args.dataset.read_bytes()
    encoder = E5Encoder(args.model_path)
    encoder.warmup()
    report = evaluate(json.loads(raw), encoder)
    report['datasetSha256'] = hashlib.sha256(raw).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    for name, metrics in report['systems'].items():
        print(name, 'falseMet', metrics['falseMet'], 'missedMet', metrics['missedMet'], 'invalidCitations', metrics['invalidCitations'])
    print('Labels human-reviewed:', report['humanReviewed'])
