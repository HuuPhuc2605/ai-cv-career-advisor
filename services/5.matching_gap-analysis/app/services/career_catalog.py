"""Versioned ESCO criteria from the existing relational catalog."""
import hashlib
import json
from app.schemas.jd_matching import Document


def career_document(career: dict, relations: list[dict], skills: dict) -> dict:
    requirements, names, segments = [], [], []
    for index, relation in enumerate(sorted(relations, key=lambda row: row['skill_id'])):
        skill = skills[relation['skill_id']]
        name = skill['name'].strip()
        if not name or relation['relation_type'] not in ('ESSENTIAL', 'OPTIONAL'):
            raise ValueError('Invalid career skill mapping')
        description = name + (' required' if relation['relation_type'] == 'ESSENTIAL' else '')
        source_id = 'esco-criteria-' + str(index // 30)
        if index % 30 == 0:
            segments.append({'sourceId': source_id, 'text': ''})
        segments[-1]['text'] += description + '\n'
        names.append(name)
        requirements.append({'description': description,
                             'evidence': [{'sourceId': source_id, 'quote': description}]})
    data = {'documentType': 'jd', 'skills': names, 'sourceSegments': segments,
            'requirements': requirements, 'language': 'en', 'schemaVersion': '2.0',
            'warnings': ['ESCO essential/optional skill criteria; proficiency levels are not inferred.']}
    Document.model_validate(data)
    if not requirements:
        raise ValueError('Career has no skill criteria')
    return data


def criteria_digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
