"""Publish explicitly approved, immutable snapshots; never modify source tables.

Reviewed exclusions from catalog/career_curation.json are applied first; --dry-run only reads
the catalog and writes the curation report.

python scripts/sync_career_catalog.py --dry-run --report docs/career-curation-report.md
python scripts/sync_career_catalog.py --approved-by <admin-uuid> --report docs/career-curation-report.md
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys
from uuid import UUID
from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cvision_runtime.backend import Backend
from app.services.career_catalog import criteria_digest, curated_document
from app.services.career_curation import Curation, Labels


def rows(store, table):
    result = []
    while True:
        page = store.rows(table, select='*', order='id', offset=str(len(result)), limit='500')
        result.extend(page)
        if len(page) < 500:
            return result


def plan(store, curation, labels=None):
    """Build every curated snapshot; return what would change without writing anything."""
    careers = rows(store, 'careers')
    skills = {s['id']: s for s in rows(store, 'skills')}
    curation.check([c['title'] for c in careers], [s['name'].strip() for s in skills.values()])
    if labels:
        labels.check([s['name'].strip() for s in skills.values()])
    links = defaultdict(list)
    for relation in rows(store, 'career_skills'):
        links[relation['career_id']].append(relation)
    existing = defaultdict(list)
    for reference in rows(store, 'matcher_catalog_versions'):
        existing[reference['career_id']].append(reference)
    pending, summary = [], []
    for career in careers:
        if not links[career['id']]:
            continue
        data, kept, removed = curated_document(career, links[career['id']], skills, curation, labels)
        uri = career.get('esco_occupation_uri')
        if not uri:
            raise ValueError('Missing ESCO occupation source')
        summary.append({'career': career['title'], 'family': curation.family[career['title']],
                        'before': len(links[career['id']]), 'kept': kept, 'removed': removed,
                        'unlabelled': [skills[r['skill_id']]['name'].strip() for r in kept
                                       if labels and not labels.terms(skills[r['skill_id']]['name'].strip())]})
        previous = existing[career['id']]
        latest = max(previous, key=lambda ref: ref['version']) if previous else None
        if latest and latest['review_status'] == 'approved' and latest['title'] == career['title'] and latest['source_uri'] == uri and criteria_digest(latest['data']) == criteria_digest(data):
            continue
        version = max((ref['version'] for ref in previous), default=0) + 1
        pending.append({'career_id': career['id'], 'title': career['title'], 'version': version, 'source_uri': uri,
                        'data': data, 'kept': kept})
    return careers, pending, summary


def publish(store, reviewer, pending):
    now = datetime.now(timezone.utc).isoformat()
    for reference in pending:
        # The operational script uses the same audited state machine as the UI.
        relations = sorted(reference['kept'], key=lambda row: row['skill_id'])
        payload = {'careerId': reference['career_id'], 'title': reference['title'], 'sourceKind': 'catalog',
            'language': 'en', 'sourceUri': reference['source_uri'], 'collectedAt': now,
            'level': 'reference', 'requirements': [{'description': r['description'], 'skillId': link['skill_id'],
                'relationType': link['relation_type']} for r, link in zip(reference['data']['requirements'], relations)]}
        draft = store.rpc('matcher_admin', p_actor=reviewer, p_operation='create',
            p_args={'payload': payload, 'data': reference['data'], 'reason': 'Reviewed catalog sync'})
        approved = store.rpc('matcher_admin', p_actor=reviewer, p_operation='approve',
            p_args={'id': draft['id'], 'expectedVersion': draft['edit_version'], 'reason': 'Reviewed catalog sync'})
        store.rpc('matcher_admin', p_actor=reviewer, p_operation='publish',
            p_args={'id': draft['id'], 'expectedVersion': approved['edit_version'], 'reason': 'Reviewed catalog sync'})


def sync(store, reviewer, curation=None, labels=None):
    reviewer = str(UUID(reviewer))
    store.rpc('user_require_admin', p_actor=reviewer)
    careers, pending, summary = plan(store, curation or Curation.load(), labels)
    publish(store, reviewer, pending)
    return {'careers': len(careers), 'published': len(pending), 'available': len(store.rpc('matcher_catalog_list'))}, pending, summary


def report(summary, curation, pending, labels=None) -> str:
    def essential(relations):
        return sum(r['relation_type'] == 'ESSENTIAL' for r in relations)
    before = sum(s['before'] for s in summary)
    removed = [r for s in summary for r in s['removed']]
    rules = Counter(r.rule for r in removed)
    lines = [f'# Lọc tiêu chí nghề — {curation.version}', '',
             'Nguồn: bảng `careers`/`career_skills`/`skills` (ESCO), không sửa bảng nguồn. '
             'Quy tắc: `catalog/career_curation.json`. Mỗi liên kết bị loại có mã quy tắc và lý do.', '',
             f'- Tổng liên kết: {before} → {before - len(removed)} (loại {len(removed)}, '
             f'trong đó {sum(r.relation_type == "ESSENTIAL" for r in removed)} ESSENTIAL).',
             f'- Nghề sẽ có snapshot mới: {len(pending)}/{len(summary)}.', '',
             '## Theo quy tắc', '', '| Quy tắc | Số liên kết loại |', '|---|---|']
    lines += [f'| `{rule}` | {count} |' for rule, count in rules.most_common()]
    lines += ['', '## Theo nghề', '',
              '| Nghề | Nhóm | Trước | Sau | ESSENTIAL trước → sau | Loại |', '|---|---|---|---|---|---|']
    for s in sorted(summary, key=lambda s: s['career'].lower()):
        before_ess = essential(s['kept']) + sum(r.relation_type == 'ESSENTIAL' for r in s['removed'])
        lines.append(f"| {s['career']} | {s['family']} | {s['before']} | {len(s['kept'])} | "
                     f"{before_ess} → {essential(s['kept'])} | {len(s['removed'])} |")
    lines += ['', '## Chi tiết liên kết bị loại', '']
    reasons = {}
    for s in sorted(summary, key=lambda s: s['career'].lower()):
        if not s['removed']:
            continue
        groups = defaultdict(list)
        for r in s['removed']:
            groups[r.rule].append(r.skill + (' **(ESSENTIAL)**' if r.relation_type == 'ESSENTIAL' else ''))
            reasons[r.rule] = r.reason if r.rule != 'tech-not-in-family' else curation.rules['techReason'].format(family='…')
        lines.append(f"### {s['career']}")
        lines += [f"- `{rule}`: {', '.join(sorted(names, key=str.lower))}" for rule, names in sorted(groups.items())]
        lines.append('')
    lines += ['## Lý do từng quy tắc', '']
    lines += [f'- `{rule}`: {reason}' for rule, reason in sorted(reasons.items())]
    if labels:
        kept = sum(len(s['kept']) for s in summary)
        left = Counter(n for s in summary for n in s['unlabelled'])
        lines += ['', f'## Nhãn cụ thể — {labels.version}', '',
                  f'- {kept - sum(left.values())}/{kept} tiêu chí còn lại được diễn đạt bằng từ khóa CV cụ thể '
                  '(`catalog/career_labels.json`); nhãn ESCO gốc giữ trong dòng nguồn `[ESCO: …]`.']
        if left:
            lines += [f'- {len(left)} kỹ năng giữ nhãn ESCO vì là kỹ năng mềm/tổ chức, không có từ khóa CV kiểm chứng được '
                      '(vẫn tính vào mẫu số, chỉ có thể là partial/not_evidenced):', '']
        lines += [f'  - {name} ({count} nghề)' for name, count in sorted(left.items(), key=lambda x: (-x[1], x[0].lower()))]
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--approved-by', help='UUID of an active Admin; required unless --dry-run')
    parser.add_argument('--dry-run', action='store_true', help='Read the catalog and report; publish nothing')
    parser.add_argument('--report', type=Path, help='Write the curation report (Markdown)')
    args = parser.parse_args()
    if not args.dry_run and not args.approved_by:
        parser.error('--approved-by is required unless --dry-run')
    config = dotenv_values(Path(__file__).resolve().parents[1] / '.env')
    store = Backend(config['SUPABASE_URL'], config['SUPABASE_SECRET_KEY'])
    curation, labels = Curation.load(), Labels.load()
    try:
        if args.dry_run:
            careers, pending, summary = plan(store, curation, labels)
            result = {'careers': len(careers), 'wouldPublish': len(pending), 'dryRun': True}
        else:
            result, pending, summary = sync(store, args.approved_by, curation, labels)
        if args.report:
            args.report.write_text(report(summary, curation, pending, labels), encoding='utf-8')
        print(result)
    finally:
        store.http.close()
