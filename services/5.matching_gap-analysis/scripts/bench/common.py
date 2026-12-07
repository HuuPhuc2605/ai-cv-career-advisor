"""Shared contract for the CV-JD benchmark (docs/benchmark-plan.md).

Evidence unit is one non-empty CV line, identified as ``<sourceId>#L<n>`` (n counts
non-empty lines from 1), the same lines the runtime matcher turns into passages.
"""
import hashlib
import json
import sys
from pathlib import Path

SERVICE = Path(__file__).resolve().parents[2]
if str(SERVICE) not in sys.path:
    sys.path.insert(0, str(SERVICE))

from app.schemas.jd_matching import Document  # noqa: E402
from app.services.jd_matcher import validate_sources  # noqa: E402
from app.services.text_rules import normalized  # noqa: E402

OUTCOMES = ('met', 'partial', 'not_evidenced')
BASES = ('explicit', 'implied')
CONDITIONS = ('single', 'and', 'or', 'mixed', 'years', 'degree', 'level', 'soft', 'other')
LANGUAGES = ('vi', 'en', 'mixed')
ORIGINS = ('synthetic-manual', 'synthetic-llm', 'anonymized-real')


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cv_lines(cv: Document) -> list[tuple[str, str, str]]:
    """(lineId, sourceId, text) for every non-empty CV line."""
    lines = []
    for source in cv.source_segments:
        number = 0
        for line in source.text.splitlines():
            if line.strip():
                number += 1
                lines.append((f'{source.source_id}#L{number}', source.source_id, line))
    return lines


def line_of_quote(lines, source_id: str, quote: str) -> str | None:
    """Map a matcher citation (a line or a clause of it) back to its line ID."""
    for line_id, line_source, text in lines:
        if line_source == source_id and quote.strip() and quote.strip() in text:
            return line_id
    return None


def item_key(case_id: str, index: int) -> str:
    return f'{case_id}:{index}'


class Case:
    def __init__(self, raw: dict):
        expected = {'id', 'family', 'language', 'domain', 'origin', 'conditions', 'cv', 'jd'}
        if set(raw) != expected:
            raise ValueError(f'Case fields must be exactly {sorted(expected)}: {raw.get("id")}')
        self.raw = raw
        self.id, self.family, self.domain = raw['id'], raw['family'], raw['domain']
        self.language, self.origin = raw['language'], raw['origin']
        if self.language not in LANGUAGES or self.origin not in ORIGINS:
            raise ValueError(f'Invalid language/origin: {self.id}')
        self.cv = Document.model_validate(raw['cv'])
        self.jd = Document.model_validate(raw['jd'])
        if self.cv.document_type != 'cv' or self.jd.document_type != 'jd':
            raise ValueError(f'Document roles swapped: {self.id}')
        validate_sources(self.cv)
        validate_sources(self.jd)
        descriptions = [normalized(r.description) for r in self.jd.requirements]
        if not descriptions or len(set(descriptions)) != len(descriptions):
            # The matcher deduplicates; duplicates would misalign labels and results.
            raise ValueError(f'Requirements must be non-empty and unique: {self.id}')
        self.conditions = raw['conditions']
        if len(self.conditions) != len(descriptions) or any(c not in CONDITIONS for c in self.conditions):
            raise ValueError(f'One valid condition per requirement required: {self.id}')
        self.lines = cv_lines(self.cv)
        if not self.lines:
            raise ValueError(f'CV has no text: {self.id}')

    def items(self):
        for index, requirement in enumerate(self.jd.requirements):
            yield item_key(self.id, index), index, requirement.description


def load_cases(path: Path, allow_real: bool = False) -> tuple[dict, list[Case]]:
    dataset = json.loads(Path(path).read_text(encoding='utf-8'))
    if set(dataset) != {'version', 'split', 'cases'}:
        raise ValueError('Dataset fields must be version, split, cases')
    if dataset['split'] not in ('example', 'dev', 'test'):
        raise ValueError('split must be example, dev or test')
    cases = [Case(raw) for raw in dataset['cases']]
    if len({case.id for case in cases}) != len(cases):
        raise ValueError('Duplicate case ID')
    if not allow_real and any(case.origin == 'anonymized-real' for case in cases):
        raise ValueError('anonymized-real cases need --allow-real and must stay out of Git')
    return dataset, cases


def read_annotations(path: Path) -> dict[str, dict]:
    """Append-only JSONL; the last record for an item wins (re-labeling)."""
    records = {}
    path = Path(path)
    if path.exists():
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if line.strip():
                record = json.loads(line)
                check_label(record, f'{path.name}:{number}')
                records[record['item']] = record
    return records


def check_label(record: dict, where: str):
    if record.get('outcome') not in OUTCOMES:
        raise ValueError(f'Invalid outcome at {where}')
    evidence = record.get('evidence')
    if not isinstance(evidence, list) or len(set(evidence)) != len(evidence):
        raise ValueError(f'Evidence must be a list of unique line IDs at {where}')
    if record['outcome'] == 'not_evidenced' and evidence:
        raise ValueError(f'not_evidenced cannot cite evidence at {where}')
    if record['outcome'] != 'not_evidenced' and not evidence:
        raise ValueError(f'met/partial need at least one evidence line at {where}')
    if record['outcome'] == 'met' and record.get('basis') not in BASES:
        raise ValueError(f'met needs basis explicit|implied at {where}')


def view_outcome(label: dict, view: str) -> str:
    """strict: a met that relies on technical implication counts as partial."""
    if view == 'strict' and label['outcome'] == 'met' and label.get('basis') == 'implied':
        return 'partial'
    return label['outcome']


class RulesOnlyEncoder:
    """Zero similarity: the matcher keeps its rule-based met/partial decisions but never
    promotes a passage by cosine. Lets matcher-v3 run before E5 is installed; the
    met decisions equal the runtime ones, the partial/not_evidenced split does not."""

    def chunks(self, text):
        return [text]

    def similarities(self, queries, passages):
        return [[0.] * len(passages) for _ in queries]


def configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
