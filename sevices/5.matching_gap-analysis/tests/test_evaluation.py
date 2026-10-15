import importlib.util
import json
import pytest
from pathlib import Path
from test_jd_matching import Encoder


def test_evaluation_compares_runtime_core_and_rejects_invalid_labels():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('evaluate_matching', root/'scripts/evaluate_matching.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    dataset = json.loads((root/'tests/evaluation/development.json').read_text(encoding='utf-8'))
    report = module.evaluate(dataset, Encoder())
    assert report['humanReviewed'] is dataset['humanReviewed']
    assert report['systems']['candidate']['falseMet'] == 0
    assert report['systems']['candidate']['missedMet'] == 0
    assert report['systems']['candidate']['invalidCitations'] == 0
    assert report['systems']['baseline']['falseMet'] > 0
    dataset['cases'][0]['expected'] = ['unknown-label']
    with pytest.raises(ValueError, match='Invalid expected label'):
        module.evaluate(dataset, Encoder())
