"""Reviewed exclusions applied on top of ESCO career links before a reference is published.

ESCO attaches every skill of an occupation group to each occupation (for example ~50 programming
languages to "software developer"), and OPTIONAL links still count in the score denominator.
The curation file names, with a reason, the links that do not reflect the occupation in practice.
Source tables are never modified; the excluded links are reported, not hidden.
"""
import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.services.text_rules import normalized

DEFAULT_RULES = Path(__file__).resolve().parents[2] / 'catalog' / 'career_curation.json'


@dataclass(frozen=True)
class Removal:
    career: str
    skill: str
    relation_type: str
    rule: str
    reason: str


class Curation:
    def __init__(self, rules: dict):
        self.version = rules['version']
        self.rules = rules
        self.family, self.family_tech = {}, {}
        for name, family in rules['families'].items():
            self.family_tech[name] = set(family['tech'])
            for title in family['careers']:
                if title in self.family:
                    raise ValueError(f'Career listed in two families: {title}')
                self.family[title] = name
        self.tech = set(rules['tech'])
        unknown = set().union(*self.family_tech.values()) - self.tech
        if unknown:
            raise ValueError(f'Family technologies missing from the tech list: {sorted(unknown)}')

    @classmethod
    def load(cls, path: Path = DEFAULT_RULES) -> 'Curation':
        return cls(json.loads(Path(path).read_text(encoding='utf-8')))

    def skill_names(self) -> set[str]:
        names = set(self.tech)
        for rule in self.rules['drop']:
            names |= set(rule['skills'])
        for rules in self.rules['careerDrop'].values():
            for rule in rules:
                names |= set(rule['skills'])
        for keep in self.rules['careerKeep'].values():
            names |= set(keep)
        return names

    def career_titles(self) -> set[str]:
        titles = set(self.family) | set(self.rules['careerDrop']) | set(self.rules['careerKeep'])
        for rule in self.rules['drop']:
            titles |= set(rule.get('exceptCareers', []))
        return titles

    def check(self, career_titles, skill_names) -> None:
        """Typos would silently keep a link, so every name must exist in the source catalog."""
        problems = []
        if missing := set(career_titles) - set(self.family):
            problems.append(f'careers without a family: {sorted(missing)}')
        if unknown := self.career_titles() - set(career_titles):
            problems.append(f'unknown careers in rules: {sorted(unknown)}')
        if unknown := self.skill_names() - set(skill_names):
            problems.append(f'unknown skills in rules: {sorted(unknown)}')
        if problems:
            raise ValueError('Invalid career curation: ' + '; '.join(problems))

    def reason(self, title: str, skill: str) -> tuple[str, str] | None:
        if skill in self.rules['careerKeep'].get(title, ()):
            return None
        for rule in self.rules['careerDrop'].get(title, ()):
            if skill in rule['skills']:
                return rule['id'], rule['reason']
        family = self.family[title]
        for rule in self.rules['drop']:
            if (skill in rule['skills'] and title not in rule.get('exceptCareers', ())
                    and family not in rule.get('exceptFamilies', ())):
                return rule['id'], rule['reason']
        if skill in self.tech and skill not in self.family_tech[family]:
            return 'tech-not-in-family', self.rules['techReason'].format(family=family)
        return None

    def apply(self, title: str, relations: list[dict], skills: dict) -> tuple[list[dict], list[Removal]]:
        if title not in self.family:
            raise ValueError(f'Career has no curation family: {title}')
        kept, removed = [], []
        for relation in relations:
            name = skills[relation['skill_id']]['name'].strip()
            found = self.reason(title, name)
            if found:
                removed.append(Removal(title, name, relation['relation_type'], *found))
            else:
                kept.append(relation)
        return kept, removed


DEFAULT_LABELS = Path(__file__).resolve().parents[2] / 'catalog' / 'career_labels.json'
# Words that change how the verifier reads a requirement: "and" makes it a mixed AND/OR
# (unsupported), experience/degree words change its category, "required"/"yêu cầu" make it
# mandatory, and seniority/negation words make it unverifiable.
FORBIDDEN = re.compile(r'\b(and|và|experience|kinh nghiệm|years?|năm|degree|bachelor|university|đại học|bằng|'
                       r'certificate|certification|chứng chỉ|communication|teamwork|giao tiếp|làm việc nhóm|'
                       r'required|must|mandatory|yêu cầu|bắt buộc|phải có|advanced|expert|senior|proficient|'
                       r'thành thạo|chuyên sâu|không|not|without|or|hoặc)\b')


class Labels:
    """Concrete wording for abstract ESCO labels: alternatives a CV names literally, joined by "or"."""

    def __init__(self, rules: dict):
        self.version = rules['version']
        self.labels = {}
        for name, terms in rules['labels'].items():
            cleaned = [' '.join(t.split()) for t in terms]
            if not cleaned or any(not t or len(t) > 200 for t in cleaned):
                raise ValueError(f'Invalid label terms for {name}')
            if len({t.casefold() for t in cleaned}) != len(cleaned):
                raise ValueError(f'Duplicate label terms for {name}')
            if bad := [t for t in cleaned if FORBIDDEN.search(normalized(t))]:
                raise ValueError(f'Label terms for {name} change verifier semantics: {bad}')
            self.labels[name] = cleaned

    @classmethod
    def load(cls, path: Path = DEFAULT_LABELS) -> 'Labels':
        def unique(pairs):
            keys = [k for k, _ in pairs]
            if len(keys) != len(set(keys)):
                raise ValueError(f'Duplicate label keys: {sorted({k for k in keys if keys.count(k) > 1})}')
            return dict(pairs)
        return cls(json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique))

    def check(self, skill_names) -> None:
        if unknown := set(self.labels) - set(skill_names):
            raise ValueError(f'Labels for unknown skills: {sorted(unknown)}')

    def terms(self, name: str) -> list[str] | None:
        return self.labels.get(name)
