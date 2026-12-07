"""Single-concurrency durable queue worker. All source buffers live only in RAM."""
import base64
import copy
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote
from uuid import uuid4

from dotenv import load_dotenv
from cvision_runtime.backend import Backend, PersistenceError
from app.github_client import GithubConfig, GithubError, token_client
from app.github_evidence import COMPOSE_FILE, SKIP, TECH, extract, locations
from app.github_applications import CODE_ROLES, extract_applications, is_application_file, is_test_file
from app.github_resources import extract_resources, is_route_file

logger = logging.getLogger('advisor.github_worker')

# Keep one collection bounded enough for the request-side 10s UX target. The
# evidence is intentionally representative: README/manifests and the most
# relevant changed files are preferred, while the UI shows the limited scope.
MAX_COMMIT_DETAILS = 8
MAX_RELATED_PRS = 3
# Route/controller files are read so functional areas have evidence; 6 parallel reads keep this bounded.
MAX_SOURCE_FILES = 70
SOURCE_READ_BATCH_SIZE = 6
SOURCE_READ_WORKERS = 6


def readme_overview(text):
    """Extract a short, source-faithful overview from README prose and feature lists."""
    sections=[]; current_title='intro';current=[];in_code=False
    for raw in text.splitlines():
        line=raw.strip()
        if line.startswith('```') or line.startswith('~~~'):
            in_code=not in_code;continue
        if in_code or not line or line.startswith('![') or line.startswith('[!['):
            continue
        heading=re.match(r'^(#{1,6})\s+(.+?)\s*#*$',line)
        if heading:
            if not sections and not current and len(heading.group(1))==1:
                current_title='intro';continue
            sections.append((current_title,current));current_title=heading.group(2).strip().lower();current=[];continue
        line=re.sub(r'<[^>]*>',' ',line)
        line=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',line)
        line=re.sub(r'`([^`]+)`',r'\1',line)
        line=re.sub(r'^[>*\-+\s]+','',line).strip()
        if not line or re.fullmatch(r'\[[^]]+\]:\s+\S+',line):continue
        if re.search(r'(?:gh[pousr]_|github_pat_|AIza|-----BEGIN|password\s*[:=]|secret\s*[:=]|api[_ -]?key\s*[:=])',line,re.I):
            continue
        current.append(line)
    sections.append((current_title,current))
    if not any(lines for _,lines in sections):return ''
    preferred={'features','key features','what it does','overview','about','funcionalidades','funcionalidades principales','sobre el proyecto','mô tả','tính năng','tính năng chính'}
    selected=[]
    intro=next((lines for title,lines in sections if title=='intro' and lines),[])
    selected.extend(intro[:3])
    for title,lines in sections:
        if title in preferred:
            selected.extend(lines[:5]);break
    if not selected:
        selected=next((lines[:5] for _,lines in sections if lines),[])
    return '\n'.join(selected)[:1400].strip()


def log_flow(workflow_id, stage, started, started_ms, **fields):
    ended_ms = int(time.time() * 1000)
    suffix = ''.join(f' {key}={value}' for key, value in fields.items())
    logger.info('flow_timing workflow_id=%s stage=%s start_ms=%s end_ms=%s duration_ms=%.2f%s',
                workflow_id, stage, started_ms, ended_ms, (time.perf_counter()-started)*1000, suffix)


def collect(client, repo, github_id, cv):
    rid = int(repo['repositoryId'])
    metadata = ({'full_name': repo['name'], 'fork': repo['fork']}
                if repo.get('name') and 'fork' in repo else client.get(f'/repositories/{rid}'))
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
    # These three reads are independent once the immutable SHA is known. Keep
    # the fan-out bounded so the GitHub API budget remains predictable.
    with ThreadPoolExecutor(max_workers=3) as pool:
        commits_future = pool.submit(client.get, f'/repositories/{rid}/commits',
                                     {'sha': sha, 'per_page': 20})
        prs_future = pool.submit(client.get, f'/repositories/{rid}/pulls',
                                 {'state': 'closed', 'per_page': 10, 'sort': 'updated',
                                  'direction': 'desc'})
        tree_future = pool.submit(client.get, f'/repositories/{rid}/git/trees/{sha}',
                                  {'recursive': '1'})
        # Bound history at pinned SHA; GitHub numeric immutable ID, not matching email/login.
        commits = commits_future.result()
        prs = prs_future.result()
        tree = tree_future.result()
    authored = [c for c in commits if (c.get('author') or {}).get('id') == int(github_id)]
    changed = set()
    references = {}
    def commit_date(commit):
        value = (commit.get('commit') or {}).get('author') or {}
        date = value.get('date')
        return date[:10] if isinstance(date, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T.*', date) else None
    selected_authored = authored[:MAX_COMMIT_DETAILS]
    with ThreadPoolExecutor(max_workers=4) as pool:
        details = pool.map(lambda commit: client.get(f"/repositories/{rid}/commits/{commit['sha']}"), selected_authored)
        for commit, detail in zip(selected_authored, details):
            observed_date = commit_date(commit)
            changed.update(f['filename'] for f in detail.get('files', []) if f.get('status') != 'removed')
            for f in detail.get('files', []):
                if f.get('status') != 'removed':
                    reference = {'commit': commit['sha']}
                    if observed_date:
                        reference['date'] = observed_date
                    references.setdefault(f['filename'], []).append(reference)
    pr_count = 0
    eligible_prs = [pr for pr in prs if (pr.get('user') or {}).get('id') == int(github_id)
                    and pr.get('merged_at') and re.fullmatch(r'[0-9a-f]{40}', pr.get('merge_commit_sha') or '')][:MAX_RELATED_PRS]
    def pr_files(pr):
        merge = pr['merge_commit_sha']
        comparison = client.get(f'/repositories/{rid}/compare/{merge}...{sha}')
        if comparison.get('status') not in ('ahead', 'identical'):
            return merge, int(pr['number']), [], False, pr.get('merged_at')
        files = client.get(f"/repositories/{rid}/pulls/{int(pr['number'])}/files", {'per_page': 100})
        return merge, int(pr['number']), files, True, pr.get('merged_at')
    with ThreadPoolExecutor(max_workers=4) as pool:
        for merge, number, files, included, merged_at in pool.map(pr_files, eligible_prs):
            if included:
                pr_count += 1
            changed.update(f['filename'] for f in files if f.get('status') != 'removed')
            for f in files:
                if f.get('status') != 'removed':
                    reference = {'pullRequest': number, 'mergeCommit': merge}
                    if isinstance(merged_at, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T.*', merged_at):
                        reference['date'] = merged_at[:10]
                    references.setdefault(f['filename'], []).append(reference)
    candidates = [f for f in tree.get('tree', []) if f.get('type') == 'blob' and f.get('mode') in ('100644', '100755')
                  and not SKIP.search(f['path']) and int(f.get('size', 0)) <= 128*1024
                  and (f['path'].rsplit('.', 1)[-1].lower() in ('py', 'js', 'jsx', 'ts', 'tsx', 'java', 'json', 'xml', 'toml', 'txt', 'sql')
                       or f['path'].endswith('Dockerfile') or COMPOSE_FILE.search(f['path'])
                       or re.fullmatch(r'(?i)readme(?:\.(?:md|rst|txt))?',f['path'].rsplit('/',1)[-1]))]
    candidates.sort(key=lambda f: (not bool(re.fullmatch(r'(?i)readme(?:\.(?:md|rst|txt))?',f['path'].rsplit('/',1)[-1])),
                                   f['path'] not in changed, f['path'].rsplit('/', 1)[-1] not in ('package.json','requirements.txt','pom.xml','pyproject.toml','Dockerfile'),
                                   not is_route_file(f['path']), not is_application_file(f['path']), not is_test_file(f['path']), f['path']))
    limited = tree.get('truncated', False) or len(candidates)>50
    findings, size, read, project = [], 0, 0, None
    texts = {}
    cv_text = ' '.join(s.get('text', '') for s in (cv or {}).get('data', {}).get('sourceSegments', [])).lower()
    def read_file(file):
        if not re.fullmatch(r'[0-9a-f]{40}', file['sha']):
            return file, None, 0, True
        blob = client.get(f"/repositories/{rid}/git/blobs/{file['sha']}")
        if blob.get('encoding') != 'base64' or int(blob.get('size', 0)) > 128*1024:
            return file, None, 0, True
        raw = base64.b64decode(blob['content'], validate=False)
        if len(raw)>128*1024:
            return file, None, 0, True
        raw_size = len(raw)
        text = raw.decode('utf-8', errors='replace')
        if '\x00' in text:
            return file, None, raw_size, False
        return file, text, raw_size, False

    files = candidates[:MAX_SOURCE_FILES]
    with ThreadPoolExecutor(max_workers=SOURCE_READ_WORKERS) as pool:
        for offset in range(0, len(files), SOURCE_READ_BATCH_SIZE):
            stop_reading = False
            batch = files[offset:offset + SOURCE_READ_BATCH_SIZE]
            for file, text, raw_size, file_limited in pool.map(read_file, batch):
                if file_limited:
                    limited = True
                if text is None:
                    continue
                if size + raw_size > 2*1024*1024:
                    limited = True
                    stop_reading = True
                    break
                size += raw_size
                read += 1
                texts[file['path']] = text
                if re.fullmatch(r'(?i)readme(?:\.(?:md|rst|txt))?',file['path'].rsplit('/',1)[-1]):
                    description=readme_overview(text)
                    if description:
                        project={'description':description,'path':file['path'],'sha':sha,
                                 'url':f"https://github.com/{repo['name']}/blob/{sha}/{quote(file['path'],safe='/')}"}
                for item in extract(file['path'], text, file['path'] in changed, repo['fork']):
                    aliases = TECH.get(item['skill'], (item['skill'],))
                    item.update(id=str(uuid4()), references=references.get(file['path'], [])[:30],
                                coverage=('not_applicable' if cv is None else 'present' if any(re.search(r'\b'+re.escape(a)+r'\b',cv_text) for a in aliases) else 'not_seen'))
                    findings.append(item)
            if stop_reading:
                break
    # Keep at most one strongest occurrence per enum; UI reference stays local to backend.
    best = {}
    rank = {'technology': 0, 'implementation': 1, 'contribution': 2}
    for item in findings:
        if item['skill'] not in best or rank[item['level']] > rank[best[item['skill']]['level']]:
            best[item['skill']] = item
    # Where each kept skill occurs (path + feature rules in that file), for the CV project bullets.
    used = locations(findings, changed)
    for skill, item in best.items():
        item['locations'] = used.get(skill, [])
    blob_paths = [f['path'] for f in tree.get('tree', []) if f.get('type') == 'blob' and not SKIP.search(f['path'])]
    resources = extract_resources(blob_paths, texts)
    applications = extract_applications(texts, set(best), blob_paths)
    for skill, value in applications.items():
        # Broker calls, entity/model/table code or cache annotations/keys applying a declared technology
        # are implementation evidence; the files that name the areas become the skill's locations.
        # Protected routes and page file names alone never raise the level.
        item = best[skill]
        paths = list(dict.fromkeys(e['path'] for area in value['areas'] for e in area['evidence']))
        if item['level'] == 'technology' and value['role'] in CODE_ROLES:
            item['level'] = 'contribution' if not repo['fork'] and any(p in changed for p in paths) else 'implementation'
            item['locations'] = [{'path': p, 'level': item['level'], 'features': []} for p in paths[:5]]
    return {**repo, 'state': 'COMPLETED', 'findings': list(best.values()),'project':project,'resources':resources,
            'applications': applications,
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
    try:
        queue_age_ms = store.rpc('advisor_github_queue_age', p_user_id=user, p_job_id=jid)
        queue_end_ms = int(time.time() * 1000)
        logger.info('flow_timing workflow_id=%s stage=github_queue_wait start_ms=%s end_ms=%s duration_ms=%s',
                    jid, queue_end_ms-int(queue_age_ms), queue_end_ms, queue_age_ms)
    except Exception:
        logger.warning('Queue wait measurement unavailable workflow_id=%s', jid)
    persisted = copy.deepcopy(job['repos'])
    try:
        started, started_ms = time.perf_counter(), int(time.time() * 1000)
        verified = client.verify(credentials['github_id'], job['repos']) or {}
        log_flow(jid, 'github_permission_precheck', started, started_ms, repos=len(job['repos']))
        pending = []
        for index, repo in enumerate(job['repos']):
            if repo['state'] == 'COMPLETED':
                continue
            repo.update(verified.get(int(repo['repositoryId']), repo))
            pending.append((index, copy.deepcopy(repo)))

        def collect_one(index, repo):
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            try:
                value = collect(client, repo, credentials['github_id'], job['cv'])
                scope = value.get('scope', {})
                log_flow(jid, 'github_repo_collection', started, started_ms, repo_index=index,
                         files=scope.get('files', 0), findings=len(value.get('findings', [])))
                return index, value
            except GithubError as error:
                log_flow(jid, 'github_repo_collection', started, started_ms, repo_index=index, error=error.code)
                return index, {**repo, 'state': 'FAILED', 'findings': [], 'error': error.code}
            except Exception as error:
                log_flow(jid, 'github_repo_collection', started, started_ms, repo_index=index, error=type(error).__name__)
                return index, {**repo, 'state': 'FAILED', 'findings': [], 'error': 'GITHUB_UNAVAILABLE'}

        if pending:
            with ThreadPoolExecutor(max_workers=min(3, len(pending))) as pool:
                futures = [pool.submit(collect_one, index, repo) for index, repo in pending]
                for future in as_completed(futures):
                    index, value = future.result()
                    job['repos'][index] = value

        # Recheck every selected repo immediately before one atomic evidence write.
        started, started_ms = time.perf_counter(), int(time.time() * 1000)
        client.verify(credentials['github_id'], job['repos'])
        log_flow(jid, 'github_permission_commit_check', started, started_ms, repos=len(job['repos']))
        started, started_ms = time.perf_counter(), int(time.time() * 1000)
        rpc(user, 'progress', id=jid, token=token, repos=job['repos'], done=True)
        log_flow(jid, 'github_evidence_persist', started, started_ms, repos=len(job['repos']))
        logger.info('workflow_result workflow_id=%s outcome=success', jid)
    except GithubError as error:
        # Never persist new findings when live permission validation failed.
        safe = []
        for old, current in zip(persisted, job['repos']):
            if old['state'] == 'COMPLETED':
                safe.append(old)
            else:
                safe.append({**current, 'findings': [], 'state': 'FAILED', 'error': error.code})
        rpc(user, 'progress', id=jid, token=token, repos=safe, done=True)
        logger.info('workflow_result workflow_id=%s outcome=failed', jid)
    except Exception as error:
        logger.warning('GitHub job failed workflow_id=%s type=%s', jid, type(error).__name__)
        safe = [{**old, 'findings': [], 'state': 'FAILED', 'error': 'GITHUB_UNAVAILABLE'}
                if old['state'] != 'COMPLETED' else old for old in persisted]
        try:
            rpc(user, 'progress', id=jid, token=token, repos=safe, done=True)
        except Exception:
            logger.error('GitHub job finalization failed workflow_id=%s', jid)
        logger.info('workflow_result workflow_id=%s outcome=failed', jid)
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
        time.sleep(0.5)


if __name__ == '__main__':
    main()
