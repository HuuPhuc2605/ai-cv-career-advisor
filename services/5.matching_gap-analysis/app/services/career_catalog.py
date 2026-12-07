"""Versioned ESCO criteria from the existing relational catalog."""
import hashlib
import json
from app.schemas.jd_matching import Document


def career_document(career: dict, relations: list[dict], skills: dict, notes: tuple[str, ...] = (), labels=None) -> dict:
    requirements, names, segments = [], [], []
    for index, relation in enumerate(sorted(relations, key=lambda row: row['skill_id'])):
        skill = skills[relation['skill_id']]
        name = skill['name'].strip()
        if not name or relation['relation_type'] not in ('ESSENTIAL', 'OPTIONAL'):
            raise ValueError('Invalid career skill mapping')
        terms = labels.terms(name) if labels else None
        # A concrete label lists alternatives a CV names literally; the verifier treats "or" as any-of.
        label = ' or '.join(terms) if terms else name
        description = label + (' required' if relation['relation_type'] == 'ESSENTIAL' else '')
        source_id = 'esco-criteria-' + str(index // 30)
        if index % 30 == 0:
            segments.append({'sourceId': source_id, 'text': ''})
        # The source line keeps the ESCO label so a reviewer can trace the rewording.
        segments[-1]['text'] += description + (f' [ESCO: {name}]' if terms else '') + '\n'
        names.extend(t for t in (terms or [name]) if t not in names)
        requirements.append({'description': description,
                             'evidence': [{'sourceId': source_id, 'quote': description}]})
    if len(names) > 300:
        raise ValueError(f"Too many skill terms for {career.get('title')}: {len(names)}")
    data = {'documentType': 'jd', 'skills': names, 'sourceSegments': segments,
            'requirements': requirements, 'language': 'en', 'schemaVersion': '2.0',
            'warnings': ['ESCO essential/optional skill criteria; proficiency levels are not inferred.', *notes]}
    Document.model_validate(data)
    if not requirements:
        raise ValueError('Career has no skill criteria')
    return data


def criteria_digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def curated_document(career: dict, relations: list[dict], skills: dict, curation, labels=None) -> tuple[dict, list[dict], list]:
    """Apply reviewed exclusions, then build the snapshot from the links that remain."""
    kept, removed = curation.apply(career['title'], relations, skills)
    notes = (f'Curated with {curation.version}: {len(removed)} of {len(relations)} ESCO links excluded '
             'as not reflecting this occupation in practice.',) if removed else ()
    if labels:
        reworded = sum(bool(labels.terms(skills[r['skill_id']]['name'].strip())) for r in kept)
        notes += (f'Labels from {labels.version}: {reworded} of {len(kept)} criteria reworded as concrete CV keywords; '
                  'the ESCO label is kept in the source line.',)
    return career_document(career, kept, skills, notes, labels), kept, removed
