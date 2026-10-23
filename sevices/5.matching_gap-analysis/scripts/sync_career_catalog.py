"""Publish explicitly approved, immutable snapshots; never modify source tables."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys
from uuid import UUID
from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cvision_runtime.backend import Backend
from app.services.career_catalog import career_document, criteria_digest


def rows(store, table):
    result = []
    while True:
        page = store.rows(table, select='*', order='id', offset=str(len(result)), limit='500')
        result.extend(page)
        if len(page) < 500:
            return result


def sync(store, reviewer):
    reviewer = str(UUID(reviewer))
    store.rpc('user_require_admin', p_actor=reviewer)
    careers = rows(store, 'careers')
    skills = {s['id']: s for s in rows(store, 'skills')}
    links = defaultdict(list)
    for relation in rows(store, 'career_skills'):
        links[relation['career_id']].append(relation)
    existing = defaultdict(list)
    for reference in rows(store, 'matcher_catalog_versions'):
        existing[reference['career_id']].append(reference)
    pending = []
    for career in careers:
        if not links[career['id']]:
            continue
        data = career_document(career, links[career['id']], skills)
        uri = career.get('esco_occupation_uri')
        if not uri:
            raise ValueError('Missing ESCO occupation source')
        previous = existing[career['id']]
        latest = max(previous, key=lambda ref: ref['version']) if previous else None
        if latest and latest['review_status'] == 'approved' and latest['title'] == career['title'] and latest['source_uri'] == uri and criteria_digest(latest['data']) == criteria_digest(data):
            continue
        version = max((ref['version'] for ref in previous), default=0) + 1
        now = datetime.now(timezone.utc).isoformat()
        pending.append({'id': f"esco_{career['id']}_v{version}", 'career_id': career['id'],
            'title': career['title'], 'version': version, 'language': 'en', 'source_kind': 'catalog',
            'source_uri': uri, 'collected_at': now, 'review_status': 'approved',
            'reviewed_by': reviewer, 'reviewed_at': now, 'data': data})
    # Validate every career before publishing any; batch writes are transactional.
    for reference in pending:
        # The operational script uses the same audited state machine as the UI.
        payload = {'careerId': reference['career_id'], 'title': reference['title'], 'sourceKind': 'catalog',
            'language': 'en', 'sourceUri': reference['source_uri'], 'collectedAt': reference['collected_at'],
            'level': 'reference', 'requirements': [{'description': r['description'], 'skillId': link['skill_id'],
                'relationType': link['relation_type']} for r, link in zip(reference['data']['requirements'],
                    sorted(links[reference['career_id']], key=lambda row: row['skill_id']))]}
        draft = store.rpc('matcher_admin', p_actor=reviewer, p_operation='create',
            p_args={'payload': payload, 'data': reference['data'], 'reason': 'Reviewed catalog sync'})
        approved = store.rpc('matcher_admin', p_actor=reviewer, p_operation='approve',
            p_args={'id': draft['id'], 'expectedVersion': draft['edit_version'], 'reason': 'Reviewed catalog sync'})
        store.rpc('matcher_admin', p_actor=reviewer, p_operation='publish',
            p_args={'id': draft['id'], 'expectedVersion': approved['edit_version'], 'reason': 'Reviewed catalog sync'})
    return {'careers': len(careers), 'published': len(pending), 'available': len(store.rpc('matcher_catalog_list'))}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--approved-by', required=True)
    args = parser.parse_args()
    config = dotenv_values(Path(__file__).resolve().parents[1] / '.env')
    store = Backend(config['SUPABASE_URL'], config['SUPABASE_SECRET_KEY'])
    try:
        print(sync(store, args.approved_by))
    finally:
        store.http.close()
