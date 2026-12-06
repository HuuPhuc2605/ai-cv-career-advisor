"""Read-only deployment diagnosis. Never prints credentials or user data."""
import json
from pathlib import Path
import sys

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'packages'))
from cvision_runtime.backend import Backend, PersistenceError


def persistence_failure(error):
    """Return a safe, actionable doctor result without exposing credentials."""
    if error.status == 401:
        return {'ready': False, 'status': error.status, 'code': 'INVALID_API_KEY'}
    if error.status == 403:
        return {'ready': False, 'status': error.status, 'code': 'API_KEY_FORBIDDEN'}
    return {'ready': False, 'status': error.status, 'code': error.code or 'PERSISTENCE_UNAVAILABLE'}


def inspect(config):
    checks = {}
    required = ('SUPABASE_URL', 'SUPABASE_SECRET_KEY', 'GEMINI_API_KEY')
    for key in required:
        checks[key] = {'ready': bool(config.get(key))}
    checks['internalKey'] = {'ready': len(config.get('CV_BUILDER_INTERNAL_KEY') or '') >= 32}
    checks['model'] = {'ready': bool(config.get('CV_BUILDER_MODEL') or config.get('ADVISOR_MODEL'))}
    if not all(config.get(k) for k in required[:2]):
        return checks
    backend = Backend(config['SUPABASE_URL'], config['SUPABASE_SECRET_KEY'])
    try:
        for name, args in (
            ('cv_builder_operation', dict(p_user_id='', p_action='health', p_args={})),
            ('cv_builder_purge_status', dict(p_user_id='')),
        ):
            try:
                value = backend.rpc(name, **args)
                checks[name] = {'ready': isinstance(value, dict) and (name != 'cv_builder_operation' or value.get('contractVersion') == 1)}
            except PersistenceError as error:
                checks[name] = persistence_failure(error)
        # The preview endpoint calls this source fence directly. A synthetic
        # owner/draft must be rejected as unavailable; a missing RPC means
        # preview would fail every time although health still passes.
        try:
            backend.rpc('cv_builder_check_source',
                        p_user='00000000-0000-0000-0000-000000000000',
                        p_draft='00000000-0000-0000-0000-000000000000')
            checks['cv_builder_check_source'] = {'ready': False, 'code': 'UNEXPECTED_SUCCESS'}
        except PersistenceError as error:
            checks['cv_builder_check_source'] = {
                'ready': error.code not in ('PGRST202', 'PGRST205', '42883')
                         and error.status not in (401, 403, 503),
                'code': error.code or ('INVALID_API_KEY' if error.status == 401 else 'PERSISTENCE_UNAVAILABLE'),
            }
        # Appearance-only save, stale-source approval, and approved-snapshot
        # export claim are required by the legacy-draft compatibility path.
        for name, args in (
            ('cv_builder_save_appearance', dict(p_user_id='00000000-0000-0000-0000-000000000000',
                p_draft='00000000-0000-0000-0000-000000000000', p_expected_version=1,
                p_request_id='00000000-0000-0000-0000-000000000000', p_profile={})),
            ('cv_builder_approve_snapshot', dict(p_user_id='00000000-0000-0000-0000-000000000000',
                p_draft='00000000-0000-0000-0000-000000000000', p_expected_version=1,
                p_revision_id='00000000-0000-0000-0000-000000000000', p_content_hash='')),
            ('cv_builder_claim_export_snapshot', dict(p_user='00000000-0000-0000-0000-000000000000',
                p_job='00000000-0000-0000-0000-000000000000', p_token='00000000-0000-0000-0000-000000000000')),
            ('cv_builder_create_export_snapshot', dict(p_user_id='00000000-0000-0000-0000-000000000000',
                p_draft='00000000-0000-0000-0000-000000000000', p_expected_version=1,
                p_request_id='00000000-0000-0000-0000-000000000000')),
            ('cv_builder_finish_export_snapshot', dict(p_user='00000000-0000-0000-0000-000000000000',
                p_job='00000000-0000-0000-0000-000000000000', p_token='00000000-0000-0000-0000-000000000000', p_result={})),
        ):
            try:
                backend.rpc(name, **args)
                checks[name] = {'ready': False, 'code': 'UNEXPECTED_SUCCESS'}
            except PersistenceError as error:
                checks[name] = {
                    'ready': error.code not in ('PGRST202', 'PGRST205', '42883') and error.status != 401,
                    'code': error.code or ('INVALID_API_KEY' if error.status == 401 else 'PERSISTENCE_UNAVAILABLE'),
                }
        # Confirm Advisor004 too; empty owner UUID cannot expose any user's data.
        try:
            backend.rpc('advisor_builder_evidence', p_user_id='00000000-0000-0000-0000-000000000000',
                        p_job_id='00000000-0000-0000-0000-000000000000')
            checks['advisorEvidence'] = {'ready': True}
        except PersistenceError as error:
            checks['advisorEvidence'] = {
                'ready': error.code == 'P0002',
                'code': error.code or ('INVALID_API_KEY' if error.status == 401 else 'PERSISTENCE_UNAVAILABLE'),
            }
        # An empty selection is rejected before any DELETE; 22023 proves the
        # owner-scoped bulk-delete RPC is deployed without mutating data.
        try:
            backend.rpc('advisor_github_delete_jobs', p_user_id='00000000-0000-0000-0000-000000000000',
                        p_job_ids=[])
            checks['githubBulkDelete'] = {'ready': False, 'code': 'UNEXPECTED_SUCCESS'}
        except PersistenceError as error:
            checks['githubBulkDelete'] = {
                'ready': error.code == '22023',
                'code': error.code or ('INVALID_API_KEY' if error.status == 401 else 'PERSISTENCE_UNAVAILABLE'),
            }
    finally:
        backend.http.close()
    key = config['SUPABASE_SECRET_KEY']
    headers = {'apikey': key, 'Authorization': 'Bearer ' + key}
    try:
        bucket = config.get('CV_BUILDER_STORAGE_BUCKET') or 'cv-builder-exports'
        reply = httpx.get(config['SUPABASE_URL'].rstrip('/') + '/storage/v1/bucket/' + bucket,
                          headers=headers, timeout=15, follow_redirects=False)
        checks['privateBucket'] = {
            'ready': reply.is_success and reply.json().get('public') is False,
            'status': reply.status_code,
            **({} if reply.is_success else {'code': 'STORAGE_UNAVAILABLE'}),
        }
    except (httpx.HTTPError, ValueError):
        checks['privateBucket'] = {'ready': False, 'code': 'STORAGE_UNAVAILABLE'}
    return checks


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'services/6.advisor_chatbot-service/.env'
    result = inspect(dotenv_values(path))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result and all(c['ready'] for c in result.values()) else 1)
