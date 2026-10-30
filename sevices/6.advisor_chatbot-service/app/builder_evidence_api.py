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


class EvidenceInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    userId: UUID
    jobId: UUID


def attach_builder_evidence(app, access):
    @app.post('/internal/cv-builder/evidence')
    def evidence(body: EvidenceInput, x_cv_builder_assertion: str = Header(default='')):
        key = os.getenv('CV_BUILDER_INTERNAL_KEY', '')
        if len(key) < 32:
            raise HTTPException(503, 'Builder connection not configured')
        try:
            timestamp, signature = x_cv_builder_assertion.split(':', 1)
            message = f'cv-builder:{body.userId}:{body.jobId}:{timestamp}'
            expected = hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()
            if abs(time.time()-int(timestamp)) > 30 or not hmac.compare_digest(signature, expected):
                raise ValueError()
        except ValueError:
            raise HTTPException(401, 'Invalid service assertion') from None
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
                raise HTTPException(
                    409,
                    'GitHub connection expired or repository evidence is unavailable; '
                    'reconnect GitHub and read the repository again.',
                ) from None
            api_failure(error)
