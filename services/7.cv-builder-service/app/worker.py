"""One durable job at a time; source checks bracket every external operation."""
import os
import logging
import time
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from cvision_runtime.backend import Backend
from app.clients import Generator, Sources, Storage
from app.config import configure_runtime
from app.domain import digest, initial_sections, normalize_project_sections, repo_use_sections, validate_sections
from app.pdf import render

logger = logging.getLogger('cv_builder.worker')


def work(store, sources, generator, storage):
    def flow(job_id, name, started, started_ms, **fields):
        end_ms = int(time.time() * 1000)
        extras = ''.join(f' {key}={value}' for key, value in fields.items())
        logger.info('flow_timing workflow_id=%s stage=%s start_ms=%s end_ms=%s duration_ms=%.2f%s',
                    job_id, name, started_ms, end_ms, (time.perf_counter()-started)*1000, extras)

    def timed(name, operation):
        started = time.perf_counter()
        try:
            return operation()
        finally:
            logger.info('stage_timing stage=%s duration_ms=%.2f', name, (time.perf_counter()-started)*1000)

    def op(user, action, **args):
        if action == 'claim_export_snapshot':
            return store.rpc('cv_builder_claim_export_snapshot', p_user=user, p_job=args['id'], p_token=args['token'])
        if action == 'finish_export_snapshot':
            return store.rpc('cv_builder_finish_export_snapshot', p_user=user, p_job=args['id'], p_token=args['token'],
                              p_result=args.get('result', {}))
        return store.rpc('cv_builder_operation', p_user_id=user, p_action=action, p_args=args)
    cleanup = op('', 'cleanup_next')
    if cleanup:
        try:
            storage.delete(cleanup['object_key'])
            op('', 'cleanup_done', objectKey=cleanup['object_key'])
            return True
        except Exception:
            op('', 'cleanup_fail', objectKey=cleanup['object_key'])
            # A stale or malformed cleanup record must not monopolize the
            # worker. Continue to the job queue in this same tick; cleanup is
            # retried later with its existing backoff.
    candidate = op('', 'next')
    if not candidate:
        return False
    user, token = candidate['user'], str(uuid4())
    try:
        candidate_job = op(user, 'job', id=candidate['id'])
        claim_action = 'claim_export_snapshot' if candidate_job.get('kind') == 'export' else 'claim'
        job = op(user, claim_action, id=candidate['id'], token=token)
    except Exception:
        # Source invalidation must not leave an unclaimable job spinning forever.
        op(user, 'invalidate_job', id=candidate['id'])
        return True
    if not job:
        return True
    workflow_id = job.get('github_job_id') or job['id']
    try:
        queue_age_ms = store.rpc('cv_builder_queue_age', p_user=user, p_job=candidate['id'])
        end_ms = int(time.time() * 1000)
        logger.info('flow_timing workflow_id=%s stage=cv_builder_queue_wait start_ms=%s end_ms=%s duration_ms=%s',
                    workflow_id, end_ms-int(queue_age_ms), end_ms, queue_age_ms)
    except Exception:
        logger.warning('Queue wait measurement unavailable workflow_id=%s', workflow_id)
    args = {'id': job['id'], 'token': token}
    stage = 'source'
    try:
        checked = {}
        def check():
            draft = op(user, 'read', draftId=job['draft_id'])
            checked['github_job_id'] = draft['github_job_id']
            source = sources.evidence(user, draft['github_job_id'])
            if source != draft['source']:
                raise ValueError('Source changed')
            store.rpc('cv_builder_check_source', p_user=user, p_draft=draft['id'])
        if job['kind'] == 'generate':
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            timed('source_verification', check)
            flow(workflow_id, 'cv_source_check', started, started_ms)
            stage = 'generation'
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            generated = timed('gemini_generation', lambda: generator.generate(job['input']))
            flow(workflow_id, 'gemini_generation', started, started_ms)
            # Technology bullets have their own validation and template fallback; a bad bullet
            # must not fail the whole CV, so they bypass the strict section fence here.
            uses_output = [s for s in generated if isinstance(s, dict) and str(s.get('id', '')).startswith('repo-uses-')]
            sections = validate_sections([s for s in generated if s not in uses_output], job['input'])
            cited = {c for section in sections for c in section['citations']}
            cv_text = ' '.join(section['content'].casefold() for section in sections)
            missing_skills = [fact for fact in job['input']['facts']
                              if fact['id'] not in cited or fact['skill'].casefold() not in cv_text]
            if missing_skills:
                sections.append({'id': 'confirmed-github-skills',
                    'title': 'Kỹ năng từ dự án' if job['input']['profile']['language']=='vi' else 'Project skills',
                    'content': ', '.join(dict.fromkeys(f['skill'] for f in missing_skills)),
                    'citations': [f['id'] for f in missing_skills]})
            # The original CV remains in the provider payload for evidence and
            # citations. Do not append uncited raw segments to the output: the
            # structured profile sections already contain those facts, and
            # copying them creates a redundant full CV section.
            field_titles = (
                ('summary', 'Giới thiệu bản thân', 'Introduction'),
                ('experience', 'Kinh nghiệm làm việc', 'Work experience'),
                ('education', 'Học vấn', 'Education'),
                ('projects', 'Dự án và thông tin bổ sung', 'Projects and additional information'),
                ('achievements', 'Thành tích và hoạt động', 'Achievements and activities'),
                ('languages', 'Ngoại ngữ', 'Languages'),
                ('skills', 'Kỹ năng do người dùng khai báo', 'User-declared skills'),
            )
            for field, vi_title, en_title in field_titles:
                title = vi_title if job['input']['profile']['language'] == 'vi' else en_title
                source = 'user:' + field
                value = job['input']['profile'][field]
                if value and source not in cited:
                    content = ', '.join(item['name'] for item in value) if field == 'skills' else value
                    sections.append({'id': 'preserved-user-' + field, 'title': title,
                        'content': content, 'citations': [source]})
            current_projects = [section for section in job['input'].get('currentSections', [])
                                if section.get('id', '').startswith('profile-project-')]
            raw_segments = [segment for segment in job['input'].get('cv', [])
                            if isinstance(segment, dict) and isinstance(segment.get('text'), str)]
            source_projects = []
            if raw_segments:
                raw_cv = {'data': {'language': job['input']['profile'].get('language', 'vi'),
                                   'sourceSegments': [
                                       {'sourceId': str(segment.get('id', '')).removeprefix('cv:'),
                                        'text': segment['text']}
                                       for segment in raw_segments]}}
                source_projects = [section for section in initial_sections(raw_cv)
                                   if section['id'].startswith('profile-project-')]
            # A legacy draft can contain six fragmented project sections even
            # though the immutable CV has two projects. Prefer the immutable
            # source whenever its project count differs from the edited copy;
            # otherwise keep the user's edits.
            raw_project_names = {section.get('content', '').splitlines()[0].strip().casefold()
                                 for section in source_projects if section.get('content')}
            current_project_text = ' '.join(section.get('content', '').casefold()
                                            for section in current_projects)
            raw_names_are_present = all(name in current_project_text for name in raw_project_names)
            if (not source_projects
                    or (len(source_projects) == len(current_projects)
                        and raw_names_are_present)):
                source_projects = current_projects
            if source_projects:
                sections = normalize_project_sections(sections, source_projects)
            sections = validate_sections(sections, job['input'])
            if job['input'].get('projectUses'):
                try:
                    project = sources.project_evidence(user, checked['github_job_id'])
                except Exception:
                    project = None  # Bullets need repository mapping; skip them rather than guess.
                    logger.warning('Project evidence unavailable workflow_id=%s', workflow_id)
                if project:
                    sections = [s for s in sections if not s['id'].startswith('repo-uses-')]
                    sections += repo_use_sections(uses_output, job['input'], project)[:max(0, 30 - len(sections))]
            stage = 'source'
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            timed('source_verification', check)
            flow(workflow_id, 'cv_source_check', started, started_ms)
            stage = 'finish'
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            op(user, 'finish', **args, sections=sections, result={'sectionCount': len(sections)})
            flow(workflow_id, 'cv_job_finish', started, started_ms, outcome='success')
            logger.info('workflow_result workflow_id=%s outcome=success', workflow_id)
        else:
            stage = 'render'
            document = job['input']
            if digest({'profile': document['profile'], 'sections': document['sections']}) != document['contentHash']:
                raise ValueError('Revision hash mismatch')
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            data = timed('pdf_render', lambda: render(document))
            flow(workflow_id, 'pdf_render', started, started_ms)
            # Export renders the owner-bound approved revision snapshot. The
            # source may legitimately be unavailable or have a newer schema;
            # rechecking it here would make old approved CVs impossible to
            # export. Generate jobs keep the source fence above and below LLM
            # work.
            stage = 'storage'
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            timed('private_storage_upload', lambda: storage.upload(job['object_key'], data))
            flow(workflow_id, 'private_storage_upload', started, started_ms)
            stage = 'finish'
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            op(user, 'finish_export_snapshot', **args,
               result={'bytes': len(data), 'revisionId': document['revisionId'], 'templateVersion': 1})
            flow(workflow_id, 'cv_job_finish', started, started_ms, outcome='success')
            logger.info('workflow_result workflow_id=%s outcome=success', workflow_id)
    except Exception as error:
        # Codes/types only: never provider bodies, profile, evidence or credentials.
        response = getattr(error, 'response', None)
        logger.warning('CV job failed workflow_id=%s kind=%s stage=%s type=%s status=%s',
                       workflow_id, job['kind'], stage, type(error).__name__, getattr(response, 'status_code', None))
        logger.info('workflow_result workflow_id=%s outcome=failed', workflow_id)
        if job.get('object_key'):
            try:
                op('', 'cleanup_register', objectKey=job['object_key'], draftId=job['draft_id'])
            except Exception:
                pass  # Purge registry persists even if process/network dies here.
        try:
            op(user, 'fail', **args)
        except Exception:
            pass  # SQL tombstone/lease fences late writes; cleanup retains candidate keys.
    return True


def main():
    load_dotenv()
    configure_runtime()
    store = Backend(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SECRET_KEY'])
    import httpx
    store.http.timeout = httpx.Timeout(5)
    sources, generator, storage = Sources(), Generator(), Storage()
    while True:
        did_work = False
        try:
            did_work = work(store, sources, generator, storage)
            Path('/tmp/cv-builder-heartbeat').write_text(str(time.time()))
        except Exception as error:
            # Keep the worker alive, but expose the safe failure coordinates.
            # Without this, a missing/incorrect rollout looks like a healthy
            # worker while queued exports remain stuck forever.
            logger.warning('worker_loop_failed type=%s code=%s status=%s',
                           type(error).__name__, getattr(error, 'code', None),
                           getattr(getattr(error, 'response', None), 'status_code', None))
        time.sleep(0.5 if did_work else 1)


if __name__ == '__main__':
    main()
