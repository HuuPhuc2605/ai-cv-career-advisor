"""Single-concurrency durable queue worker. All source buffers live only in RAM."""
import base64
import copy
import os
import re
import time
from uuid import uuid4

from dotenv import load_dotenv
from cvision_runtime.backend import Backend, PersistenceError
from app.github_client import GithubConfig, GithubError, token_client
from app.github_evidence import SKIP, TECH, extract


def collect(client, repo, github_id, cv):
    rid = int(repo['repositoryId'])
    metadata = client.get(f'/repositories/{rid}')
    # Only read pinned commit on retries, never silently advance to new default branch.
    sha = repo.get('sha')
    if not sha:
        commits = client.get(f'/repositories/{rid}/commits', {'per_page': 1})
        if not commits:
            raise GithubError('EMPTY_REPOSITORY')
        sha = commits[0]['sha']
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise GithubError('INVALID_COMMIT')
    repo.update(sha=sha, name=metadata['full_name'], fork=bool(metadata['fork']))
    # Bound history at pinned SHA; GitHub numeric immutable ID, not matching email/login.
    commits = client.get(f'/repositories/{rid}/commits', {'sha': sha, 'per_page': 20})
    authored = [c for c in commits if (c.get('author') or {}).get('id') == int(github_id)]
    changed = set()
    references = {}
    for commit in authored[:20]:
        detail = client.get(f"/repositories/{rid}/commits/{commit['sha']}")
        changed.update(f['filename'] for f in detail.get('files', []) if f.get('status') != 'removed')
        for f in detail.get('files', []):
            if f.get('status') != 'removed':
                references.setdefault(f['filename'], []).append({'commit': commit['sha']})
    prs = client.get(f'/repositories/{rid}/pulls', {'state': 'closed', 'per_page': 10, 'sort': 'updated', 'direction': 'desc'})
    pr_count = 0
    for pr in prs:
        merge = pr.get('merge_commit_sha')
        if (pr.get('user') or {}).get('id') != int(github_id) or not pr.get('merged_at') or not re.fullmatch(r'[0-9a-f]{40}', merge or ''):
            continue
        comparison = client.get(f'/repositories/{rid}/compare/{merge}...{sha}')
        if comparison.get('status') not in ('ahead', 'identical'):
            continue
        files = client.get(f"/repositories/{rid}/pulls/{int(pr['number'])}/files", {'per_page': 100})
        changed.update(f['filename'] for f in files if f.get('status') != 'removed')
        for f in files:
            if f.get('status') != 'removed':
                references.setdefault(f['filename'], []).append({'pullRequest': int(pr['number']), 'mergeCommit': merge})
        pr_count += 1
    tree = client.get(f'/repositories/{rid}/git/trees/{sha}', {'recursive': '1'})
    candidates = [f for f in tree.get('tree', []) if f.get('type') == 'blob' and f.get('mode') in ('100644', '100755')
                  and not SKIP.search(f['path']) and int(f.get('size', 0)) <= 128*1024
                  and (f['path'].rsplit('.', 1)[-1] in ('py', 'js', 'jsx', 'ts', 'tsx', 'java', 'json', 'xml', 'toml', 'txt') or f['path'].endswith('Dockerfile'))]
    candidates.sort(key=lambda f: (f['path'] not in changed, f['path'].rsplit('/', 1)[-1] not in ('package.json','requirements.txt','pom.xml','pyproject.toml'), f['path']))
    limited = tree.get('truncated', False) or len(candidates)>50
    findings, size, read = [], 0, 0
    cv_text = ' '.join(s.get('text', '') for s in cv['data'].get('sourceSegments', [])).lower()
    for file in candidates[:120][:50]:
        if not re.fullmatch(r'[0-9a-f]{40}', file['sha']):
            continue
        blob = client.get(f"/repositories/{rid}/git/blobs/{file['sha']}")
        if blob.get('encoding') != 'base64' or int(blob.get('size', 0)) > 128*1024:
            limited = True
            continue
        raw = base64.b64decode(blob['content'], validate=False)
        if len(raw)>128*1024 or size+len(raw)>2*1024*1024:
            limited = True
            break
        size += len(raw)
        read += 1
        text = raw.decode('utf-8', errors='replace')
        if '\x00' in text:
            continue
        for item in extract(file['path'], text, file['path'] in changed, repo['fork']):
            aliases = TECH.get(item['skill'], (item['skill'],))
            item.update(id=str(uuid4()), references=references.get(file['path'], [])[:30],
                        coverage='present' if any(re.search(r'\b'+re.escape(a)+r'\b',cv_text) for a in aliases) else 'not_seen')
            findings.append(item)
        del raw, text, blob
    # Keep at most one strongest occurrence per enum; UI reference stays local to backend.
    best = {}
    rank = {'technology': 0, 'implementation': 1, 'contribution': 2}
    for item in findings:
        if item['skill'] not in best or rank[item['level']] > rank[best[item['skill']]['level']]:
            best[item['skill']] = item
    return {**repo, 'state': 'COMPLETED', 'findings': list(best.values()),
            'scope': {'files': read, 'bytes': size, 'commits': len(commits), 'relatedPRs': pr_count,
                      'limited': bool(limited), 'method': 'local-rules-v1'}}


def work(store, config):
    def rpc(user, action, **args):
        return store.rpc('advisor_github', p_user_id=user, p_action=action, p_args=args)
    next_job = rpc('', 'next')
    if not next_job:
        return False
    user, jid, token = next_job['user'], next_job['id'], str(uuid4())
    try:
        job = rpc(user, 'claim', id=jid, token=token)
    except PersistenceError as error:
        if error.code in ('P0002', '22023'):
            rpc(user, 'stop', id=jid)
            return True
        raise
    try:
        credentials = rpc(user, 'credentials')
        client = token_client(config, credentials)
    except (GithubError, PersistenceError):
        rpc(user, 'stop', id=jid)
        return True
    persisted = copy.deepcopy(job['repos'])
    try:
        client.verify(credentials['github_id'], job['repos'])
        for index, repo in enumerate(job['repos']):
            if repo['state'] == 'COMPLETED':
                continue
            try:
                job['repos'][index] = collect(client, repo, credentials['github_id'], job['cv'])
            except GithubError as error:
                job['repos'][index] = {**repo, 'state': 'FAILED', 'error': error.code}
            # Recheck permission immediately before persisting private derived evidence.
            client.verify(credentials['github_id'], [repo])
            rpc(user, 'progress', id=jid, token=token, repos=job['repos'], done=index==len(job['repos'])-1)
            persisted = copy.deepcopy(job['repos'])
        # Last selected repo may already be complete on a per-repo retry/recovery.
        current = rpc(user, 'read', id=jid)
        if current['state']=='RUNNING':
            rpc(user, 'progress', id=jid, token=token, repos=job['repos'], done=True)
    except GithubError as error:
        # Persist only error state when permission/quota/deadline prevents final verification.
        safe = [{**r, 'findings': [], 'state': 'FAILED', 'error': error.code} if r['state']!='COMPLETED' else r for r in persisted]
        rpc(user, 'progress', id=jid, token=token, repos=safe, done=True)
    finally:
        client.http.close()
    return True


def main():
    load_dotenv()
    config = GithubConfig()
    store = Backend(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SECRET_KEY'])
    while True:
        try:
            if config.enabled:
                work(store, config)
            # Heartbeat contains no user data, tokens, or provider response bodies.
            with open('/tmp/advisor-github-heartbeat', 'w') as heartbeat:
                heartbeat.write(str(time.time()))
        except Exception:
            # Claims expire after crash; logs never include upstream exception bodies.
            pass
        time.sleep(3)


if __name__ == '__main__':
    main()
