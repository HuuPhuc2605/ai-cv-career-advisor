import copy
import json
import sys
from pathlib import Path

import pytest

SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE / 'scripts' / 'bench'))

import agreement  # noqa: E402
import annotate  # noqa: E402
import evaluate  # noqa: E402
import robustness  # noqa: E402
from common import Case, check_label, load_cases, read_annotations, view_outcome  # noqa: E402
from test_jd_matching import Encoder  # noqa: E402

EXAMPLE = SERVICE / 'benchmark' / 'data' / 'example.cases.json'

# A1 and A2 disagree only on ex-be-vi-01:0 (level requirement).
A1 = {
    'ex-be-vi-01:0': ('partial', ['cv#L2', 'cv#L3'], None),
    'ex-be-vi-01:1': ('met', ['cv#L3'], 'explicit'),
    'ex-be-vi-01:2': ('not_evidenced', [], None),
    'ex-be-vi-01:3': ('partial', ['cv#L6'], None),
    'ex-fe-en-01:0': ('met', ['cv#L2'], 'explicit'),
    'ex-fe-en-01:1': ('partial', ['cv#L3'], None),
    'ex-fe-en-01:2': ('met', ['cv#L4'], 'implied'),
}
A2 = {**A1, 'ex-be-vi-01:0': ('met', ['cv#L3'], 'implied'), 'ex-fe-en-01:0': ('met', ['cv#L1', 'cv#L2'], 'explicit')}


def records(name, labels):
    _, cases = load_cases(EXAMPLE)
    text = {key: description for case in cases for key, _, description in case.items()}
    return {key: {'item': key, 'annotator': name, 'requirement': text[key], 'outcome': o, 'evidence': e,
                  'basis': b, 'note': ''} for key, (o, e, b) in labels.items()}


def test_example_cases_are_valid_and_line_ids_are_stable():
    _, cases = load_cases(EXAMPLE)
    assert [line_id for line_id, _, _ in cases[0].lines][:2] == ['cv#L1', 'cv#L2']
    assert len([k for case in cases for k in case.items()]) == 7


def test_committed_splits_are_valid_and_runnable():
    for path in sorted((SERVICE / 'benchmark').glob('*/*.cases.json')):
        _, cases = load_cases(path)
        for case in cases:  # runtime core must accept every case
            assert len(evaluate.matcher_system(evaluate.MatcherV3(Encoder()))(case)) == len(case.conditions)


def test_case_validation_rejects_misaligned_or_private_data():
    raw = json.loads(EXAMPLE.read_text(encoding='utf-8'))['cases'][1]
    broken = copy.deepcopy(raw); broken['conditions'] = ['or']
    with pytest.raises(ValueError, match='condition'):
        Case(broken)
    duplicate = copy.deepcopy(raw); duplicate['jd']['requirements'][1] = copy.deepcopy(raw['jd']['requirements'][0])
    with pytest.raises(ValueError, match='unique'):
        Case(duplicate)
    with pytest.raises(ValueError, match='need at least one'):
        check_label({'outcome': 'partial', 'evidence': []}, 'x')
    with pytest.raises(ValueError, match='cannot cite'):
        check_label({'outcome': 'not_evidenced', 'evidence': ['cv#L1']}, 'x')
    with pytest.raises(ValueError, match='basis'):
        check_label({'outcome': 'met', 'evidence': ['cv#L1']}, 'x')


def test_annotate_writes_resumable_validated_labels(tmp_path):
    output = tmp_path / 'example.A1.jsonl'
    answers = iter(['x', 'p', '9', '2,3', 'note', 'm', '3', 'y', '', 'q'])
    written = annotate.run(EXAMPLE, 'A1', output, None, None, ask=lambda _: next(answers), say=lambda *_: None)
    saved = read_annotations(output)
    assert written == 2
    assert saved['ex-be-vi-01:0']['evidence'] == ['cv#L2', 'cv#L3'] and saved['ex-be-vi-01:0']['note'] == 'note'
    assert saved['ex-be-vi-01:1']['basis'] == 'explicit'
    answers = iter(['n', '', 'q'])  # resume starts at the first unlabeled item
    annotate.run(EXAMPLE, 'A1', output, None, None, ask=lambda _: next(answers), say=lambda *_: None)
    assert read_annotations(output)['ex-be-vi-01:2']['outcome'] == 'not_evidenced'


def test_kappa_disagreement_and_adjudicated_gold():
    assert agreement.cohen_kappa([('met', 'met'), ('partial', 'met'), ('not_evidenced', 'not_evidenced'),
                                  ('partial', 'partial')]) == pytest.approx(0.63636, abs=1e-4)
    _, cases = load_cases(EXAMPLE)
    annotations = {'A1': records('A1', A1), 'A2': records('A2', A2)}
    report, gold = agreement.build(cases, annotations, {})
    assert report['pending'] == ['ex-be-vi-01:0']
    assert report['pairs']['A1~A2']['shared'] == 7
    assert gold['ex-fe-en-01:0']['evidence'] == ['cv#L2', 'cv#L1']  # union of agreeing annotators
    adjudication = records('ADJ', {'ex-be-vi-01:0': ('partial', ['cv#L3'], None)})
    report, gold = agreement.build(cases, annotations, adjudication)
    assert not report['pending'] and gold['ex-be-vi-01:0']['source'] == 'adjudication'
    stale = records('A1', A1); stale['ex-fe-en-01:2']['requirement'] = 'old text'
    with pytest.raises(ValueError, match='re-label'):
        agreement.build(cases, {'A1': stale, 'A2': annotations['A2']}, adjudication)


def gold_items():
    _, cases = load_cases(EXAMPLE)
    annotations = {'A1': records('A1', A1), 'A2': records('A2', A2)}
    _, gold = agreement.build(cases, annotations, records('ADJ', {'ex-be-vi-01:0': ('partial', ['cv#L3'], None)}))
    return cases, gold


def test_evaluate_runs_all_systems_with_bootstrap_and_reference():
    cases, gold = gold_items()
    perfect = {k: {'outcome': v['outcome'], 'evidence': v['evidence']} for k, v in gold.items()}
    report = evaluate.evaluate(cases, gold, ['keyword', 'matcher-v3', 'bm25', 'e5', 'hybrid'], {'fake': Encoder()},
                               {'oracle': perfect}, reference='matcher-v3@fake', resamples=50)
    assert set(report['outcome']) == {'keyword', 'matcher-v3@fake', 'oracle'}
    oracle = report['outcome']['oracle']
    assert oracle['macroF1'] == 1 and oracle['evidenceHitRate'] == 1
    assert oracle['deltaVsReference']['ci95'][0] >= 0
    v3 = report['outcome']['matcher-v3@fake']
    assert v3['invalidCitations'] == 0 and 'deltaVsReference' not in v3
    # Negated Kubernetes line must never count as met.
    assert v3['groups']['condition']['single']['n'] == 1
    assert report['retrieval']['bm25']['n'] == 6
    assert 0 < report['retrieval']['bm25']['mrr'] <= 1
    assert report['retrieval']['hybrid@fake']['n'] == 6
    assert '| oracle |' in evaluate.markdown(report)


def test_strict_view_turns_implied_met_into_partial():
    _, gold = gold_items()
    assert view_outcome(gold['ex-fe-en-01:2'], 'lenient') == 'met'
    assert view_outcome(gold['ex-fe-en-01:2'], 'strict') == 'partial'


def test_keyword_floor_respects_negation_and_or():
    _, cases = load_cases(EXAMPLE)
    result = evaluate.keyword_system(cases[0])
    assert result['ex-be-vi-01:2']['outcome'] == 'not_evidenced'  # "Chưa từng ... Kubernetes"
    assert result['ex-be-vi-01:1']['outcome'] == 'met'  # PostgreSQL or MySQL


def test_predictions_must_cover_gold():
    cases, gold = gold_items()
    with pytest.raises(ValueError, match='missing'):
        evaluate.evaluate(cases, gold, [], {}, {'partial': {}}, resamples=10)


def test_rrf_fuses_ranks_not_raw_scores():
    # Line 1 is last in BM25 but first in dense; a 100x BM25 gap must not drown it.
    fused = evaluate.rrf([100., 0., 1.], [.80, .81, .10])
    assert fused[0] > fused[1] > fused[2]
    assert fused[0] - fused[1] < fused[1] - fused[2] + 1e-3  # only rank positions matter
    assert evaluate.rrf([5., 5.], [1., 1.])[0] > evaluate.rrf([5., 5.], [1., 1.])[1]  # ties keep CV order


def test_robustness_checks_invariance_and_negation():
    _, cases = load_cases(EXAMPLE)
    assert robustness.strip_accents('Chưa từng dùng Đà Nẵng') == 'Chua tung dung Da Nang'
    runners = robustness.build_runners(['keyword', 'matcher-v3'], {'fake': Encoder()})
    report = robustness.check(cases, runners)
    for result in report.values():
        assert result['shuffle']['flipRate'] == 0 and result['distractor']['flipRate'] == 0
        assert result['negate']['n'] >= 1 and result['negate']['violations'] == 0
    assert report['keyword']['no-accents']['n'] == 4  # only the Vietnamese CV

    def ignores_negation(case):  # cites any line mentioning a requirement word, never checks denial
        return {key: {'outcome': 'met', 'evidence': [case.lines[-1][0]]} for key, _, _ in case.items()}
    broken = robustness.check(cases, {'broken': ignores_negation})['broken']
    assert broken['negate']['violations'] == broken['negate']['n'] == 7


def test_robustness_contact_header_is_never_cited():
    _, cases = load_cases(EXAMPLE)
    report = robustness.check(cases, robustness.build_runners(['matcher-v3', 'matcher-v3.1'], {'fake': Encoder()}))
    for result in report.values():
        assert result['contact']['n'] > 0
        assert result['contact']['citedHeader'] == 0 and result['contact']['flipRate'] == 0

    def cites_first_line(case):  # a system that quotes the CV header
        first = case.raw['cv']['sourceSegments'][0]['sourceId']
        return {key: {'outcome': 'partial', 'evidence': [f'{first}#L1']} for key, _, _ in case.items()}
    broken = robustness.check(cases, {'broken': cites_first_line})['broken']['contact']
    assert broken['citedHeader'] == broken['n']


def test_single_annotator_with_retest_subset(tmp_path):
    _, cases = load_cases(EXAMPLE)
    subset = annotate.sample_keys(cases, 3, 7)
    assert subset == annotate.sample_keys(cases, 3, 7) and len(subset) == 3  # stable for resume
    answers = iter(['n', ''] * 3)
    output = tmp_path / 'example.A1R.jsonl'
    annotate.run(EXAMPLE, 'A1R', output, 2, None, ask=lambda _: next(answers), say=lambda *_: None, sample=3)
    assert set(read_annotations(output)) == subset

    retest = {k: v for k, v in records('A1R', A2).items() if k in {'ex-be-vi-01:0', 'ex-fe-en-01:2'}}
    report, gold = agreement.build(cases, {'A1': records('A1', A1), 'A1R': retest}, {}, primary='A1')
    assert report['pairs']['A1~A1R']['shared'] == 2
    assert report['pending'] == ['ex-be-vi-01:0']  # retest disagrees -> self-adjudicate
    assert len(gold) == 6 and gold['ex-be-vi-01:1']['source'] == 'single'
    assert gold['ex-fe-en-01:2']['source'] == 'agreement'
    with pytest.raises(ValueError, match='Primary'):
        agreement.build(cases, {'A1R': retest}, {}, primary='A1')
