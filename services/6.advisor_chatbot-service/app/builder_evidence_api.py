"""Narrow service-to-service evidence contract with short-lived HMAC assertion."""
import hashlib
import hmac
import os
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from fastapi import Header, HTTPException
from pydantic import BaseModel, ConfigDict
from cvision_runtime.backend import PersistenceError, api_failure
from app.github_evidence import FEATURES, MAX_LOCATIONS, purposes
from app.github_applications import MAX_AREAS, MAX_EVIDENCE, ROLES
from app.github_resources import resource_name


class EvidenceInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    userId: UUID
    jobId: UUID


def check_assertion(body: EvidenceInput, assertion: str):
    key = os.getenv('CV_BUILDER_INTERNAL_KEY', '')
    if len(key) < 32:
        raise HTTPException(503, 'Builder connection not configured')
    try:
        timestamp, signature = assertion.split(':', 1)
        message = f'cv-builder:{body.userId}:{body.jobId}:{timestamp}'
        expected = hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()
        if abs(time.time()-int(timestamp)) > 30 or not hmac.compare_digest(signature, expected):
            raise ValueError()
    except ValueError:
        raise HTTPException(401, 'Invalid service assertion') from None


SOURCE_CONFLICT = ('GitHub connection expired or repository evidence is unavailable; '
                   'reconnect GitHub and read the repository again.')


def project_findings(repo: dict) -> list[dict]:
    """Locations and rule-based purposes per finding; older jobs only stored one path per skill."""
    findings = [f for f in repo.get('findings') or [] if isinstance(f, dict)]
    features = {}
    for f in findings:
        if f.get('skill') in FEATURES and isinstance(f.get('path'), str):
            features.setdefault(f['path'], set()).add(f['skill'])
    result = []
    for f in findings:
        places = [l for l in f.get('locations') or [] if isinstance(l, dict) and isinstance(l.get('path'), str)]
        if not places and isinstance(f.get('path'), str):
            places = [{'path': f['path'], 'level': f.get('level'),
                       'features': sorted(features.get(f['path'], set()) - {f.get('skill')})}]
        result.append({'id': f.get('id'), 'skill': f.get('skill'), 'level': f.get('level'),
                       'locations': places[:MAX_LOCATIONS], 'purposes': purposes(f.get('skill'), places)})
    return result


def project_resources(repo: dict) -> dict:
    """Functional areas with evidence; jobs collected before 2026-12-07 have none."""
    value = repo.get('resources') if isinstance(repo.get('resources'), dict) else {}
    items = [{'name': item['name'], 'evidence': [e for e in item.get('evidence') or [] if isinstance(e, dict)][:3]}
             for item in value.get('items') or []
             if isinstance(item, dict) and isinstance(item.get('name'), str) and resource_name(item['name']) == item['name']]
    return {'httpRoutes': value.get('httpRoutes') is True, 'items': items[:20]}


def project_applications(repo: dict) -> dict:
    """Where brokers/databases are applied, per skill; jobs collected before 2026-12-08 have none."""
    value = repo.get('applications') if isinstance(repo.get('applications'), dict) else {}
    result = {}
    for skill, entry in value.items():
        if skill not in ROLES or not isinstance(entry, dict) or entry.get('role') != ROLES[skill]:
            continue
        areas = [{'name': area['name'], 'evidence': [e for e in area.get('evidence') or [] if isinstance(e, dict)][:MAX_EVIDENCE]}
                 for area in entry.get('areas') or []
                 if isinstance(area, dict) and isinstance(area.get('name'), str) and resource_name(area['name']) == area['name']]
        if areas:
            result[skill] = {'role': entry['role'], 'areas': areas[:MAX_AREAS]}
    return result


def attach_builder_evidence(app, access):
    @app.post('/internal/cv-builder/project-evidence')
    def project_evidence(body: EvidenceInput, x_cv_builder_assertion: str = Header(default='')):
        # Owner-scoped snapshot of what the Builder already fenced with /evidence; no live
        # GitHub call, because the Builder checks live access on that endpoint in the same flow.
        check_assertion(body, x_cv_builder_assertion)
        user = str(body.userId)
        try:
            if app.state.github_store.rpc('user_access', p_user_id=user).get('blocked') is not False:
                raise HTTPException(403, 'Account unavailable')
            result = app.state.github_store.rpc('advisor_builder_project_evidence', p_user_id=user, p_job_id=str(body.jobId))
        except PersistenceError as error:
            if error.code == 'P0002':
                raise HTTPException(409, SOURCE_CONFLICT) from None
            api_failure(error)
        return {'jobId': result.get('jobId'), 'repos': [
            {'repositoryId': repo.get('repositoryId'), 'name': repo.get('name'), 'sha': repo.get('sha'),
             'project': repo.get('project'), 'resources': project_resources(repo),
             'applications': project_applications(repo), 'findings': project_findings(repo)}
            for repo in result.get('repos') or [] if isinstance(repo, dict) and repo.get('state') == 'COMPLETED']}

    @app.post('/internal/cv-builder/evidence')
    def evidence(body: EvidenceInput, x_cv_builder_assertion: str = Header(default='')):
        check_assertion(body, x_cv_builder_assertion)
        user = str(body.userId)
        try:
            def user_status():
                return app.state.github_store.rpc('user_access', p_user_id=user)
            def snapshot():
                return app.state.github_store.rpc('advisor_builder_evidence', p_user_id=user, p_job_id=str(body.jobId))
            with ThreadPoolExecutor(max_workers=2) as pool:
                status_future = pool.submit(user_status)
                snapshot_future = pool.submit(snapshot)
                status = status_future.result()
                result = snapshot_future.result()
            if status.get('blocked') is not False:
                raise HTTPException(403, 'Account unavailable')
            repos = result.get('repos', [])
            if not isinstance(repos, list) or not any(
                isinstance(repo, dict) and repo.get('state') == 'COMPLETED'
                for repo in repos
            ):
                raise HTTPException(409, 'Repository evidence is not ready; read at least one repository successfully.')
            client, credentials, verified = access(user, [{'repositoryId': repo['repositoryId']} for repo in repos], include_repositories=True)
            try:
                if any(int(repo['repositoryId']) not in verified for repo in repos):
                    raise HTTPException(409, 'Repository access changed')
            finally:
                client.http.close()
            return result
        except PersistenceError as error:
            # P0002 is raised when the job is missing, deleted, tied to an
            # expired OAuth connection, or has a different connection
            # generation. This is a source conflict for CV Builder, not a
            # generic 404: the client must reconnect and collect fresh proof.
            if error.code == 'P0002':
                raise HTTPException(409, SOURCE_CONFLICT) from None
            api_failure(error)
