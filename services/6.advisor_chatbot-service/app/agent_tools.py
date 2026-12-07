"""Read-only tools for the advisor agent.

The model only ever sees aliases (cv1, m1, gh1) for the sources the user allowed when the
session was created. Each tool resolves an alias against that allowlist and reads through the
existing owner-bound RPCs, so an id outside the binding can never be requested. Results are
returned as citable source keys; errors are returned to the model instead of failing the turn.
"""
import json
import re

from cvision_runtime.backend import PersistenceError
from app.builder_evidence_api import project_applications, project_findings, project_resources

TOOL_CHARS = 8000
TURN_CHARS = 24000

DECLARATIONS = [
    {'name': 'get_cv', 'description': 'Read passages of one confirmed CV the user allowed. '
        'Use query to rank the most relevant passages first.',
     'parameters': {'type': 'object', 'properties': {
         'source': {'type': 'string', 'description': 'CV alias such as cv1'},
         'query': {'type': 'string', 'description': 'Optional keywords to rank passages'}},
         'required': ['source']}},
    {'name': 'get_match_result', 'description': 'Read a saved CV matching result: score summary and every '
        'requirement with outcome, reason, gap and evidence. Never recalculate the score.',
     'parameters': {'type': 'object', 'properties': {
         'source': {'type': 'string', 'description': 'Matching alias such as m1'}},
         'required': ['source']}},
    {'name': 'get_project_evidence', 'description': 'Read evidence collected from the user\'s GitHub repositories: '
        'README description, functional areas (routes/controllers), where technologies are applied '
        '(messaging, database, caching, authentication, ui, testing, containerization, realtime) with file paths, '
        'and detected skills with evidence level.',
     'parameters': {'type': 'object', 'properties': {
         'source': {'type': 'string', 'description': 'GitHub alias such as gh1'},
         'repository': {'type': 'string', 'description': 'Optional part of a repository name to read only that repository'}},
         'required': ['source']}},
]
LEVEL_TEXT = {'contribution': 'user changed these files', 'implementation': 'implemented in the repository',
              'technology': 'only declared/used; do not claim the user implemented it'}


def aliases(binding: dict) -> dict:
    """alias -> (kind, id) for exactly the allowlisted sources, in stored order."""
    sources = binding.get('sources') or {}
    result = {}
    for prefix, kind, key in (('cv', 'cv', 'cvRevisionIds'), ('m', 'matching', 'taskIds'), ('gh', 'github', 'githubJobIds')):
        for index, value in enumerate(sources.get(key) or [], 1):
            result[f'{prefix}{index}'] = (kind, str(value))
    return result


def available(binding: dict) -> list[dict]:
    names = {'cv': 'confirmed CV', 'matching': 'saved matching result', 'github': 'GitHub repository evidence'}
    return [{'source': alias, 'kind': kind, 'description': names[kind]} for alias, (kind, _) in aliases(binding).items()]


def _words(text: str) -> set[str]:
    return set(re.findall(r'\w+', text.lower()))


def _bounded(items: list[tuple[str, dict]], budget: int) -> tuple[dict, bool]:
    chosen, size = {}, 0
    for key, value in items:
        cost = len(key) + len(value['text'])
        if size + cost > budget:
            continue
        chosen[key] = value
        size += cost
    return chosen, len(chosen) != len(items)


class AgentTools:
    def __init__(self, store, github_store, user: str, binding: dict):
        self.store, self.github_store, self.user = store, github_store, user
        self.aliases = aliases(binding)
        self.sources: dict = {}
        self.steps: list[dict] = []
        self.used = 0
        self.seen: dict = {}

    def call(self, name: str, args: dict) -> dict:
        args = args if isinstance(args, dict) else {}
        signature = json.dumps([name, args], sort_keys=True, ensure_ascii=False)
        if signature in self.seen:
            return {**self.seen[signature], 'note': 'Same call already answered; use the sources above.'}
        alias = args.get('source')
        step = {'tool': name, 'source': alias if isinstance(alias, str) else '', 'ok': False, 'sources': 0}
        self.steps.append(step)
        handlers = {'get_cv': ('cv', self._cv), 'get_match_result': ('matching', self._match),
                    'get_project_evidence': ('github', self._github)}
        if name not in handlers:
            return {'error': 'unknown_tool'}
        kind, handler = handlers[name]
        target = self.aliases.get(alias) if isinstance(alias, str) else None
        if not target or target[0] != kind:
            return {'error': 'source_not_allowed', 'allowed': [a for a, (k, _) in self.aliases.items() if k == kind]}
        if self.used >= TURN_CHARS:
            return {'error': 'context_budget_exhausted'}
        try:
            items, label = handler(alias, target[1], args)
        except PersistenceError as error:
            return {'error': 'source_unavailable' if error.code in ('P0002', '22023') else 'read_failed'}
        chosen, truncated = _bounded(items, min(TOOL_CHARS, TURN_CHARS - self.used))
        self.used += sum(len(k) + len(v['text']) for k, v in chosen.items())
        self.sources.update(chosen)
        step.update(ok=True, sources=len(chosen), label=label)
        result = {'source': alias, 'label': label, 'truncated': truncated,
                  'sources': {key: value['text'] for key, value in chosen.items()}}
        self.seen[signature] = result
        return result

    def _cv(self, alias, revision_id, args):
        raw = self.store.rpc('advisor_context', p_user_id=self.user,
                             p_context={'kind': 'cv', 'cvRevisionId': revision_id})
        cv = raw.get('cv') or {}
        query = _words(args.get('query') or '') if isinstance(args.get('query'), str) else set()
        items = []
        for segment in (cv.get('data') or {}).get('sourceSegments') or []:
            sid, text = segment.get('sourceId'), segment.get('text')
            if isinstance(sid, str) and isinstance(text, str) and text.strip():
                items.append((f'cv:{alias}:{sid}', {'kind': 'cv', 'text': text[:3000]}))
        items.sort(key=lambda item: -len(query & _words(item[1]['text'])))
        label = cv.get('filename') if isinstance(cv.get('filename'), str) else 'CV'
        return items, label + (' (bản cũ)' if cv.get('superseded') else '')

    def _match(self, alias, task_id, args):
        raw = self.store.rpc('advisor_context', p_user_id=self.user,
                             p_context={'kind': 'matching', 'taskId': task_id})
        matching = raw.get('matching') or {}
        result = (matching.get('match') or {}).get('result') or {}
        items = [(f'match:{alias}:summary', {'kind': 'match', 'text': json.dumps(
            {k: result.get(k) for k in ('score', 'scoreVersion', 'mode', 'reference', 'warnings', 'mandatoryGaps')},
            ensure_ascii=False)})]
        for item in result.get('requirements') or []:
            if isinstance(item, dict) and isinstance(item.get('id'), str):
                items.append((f"match:{alias}:{item['id']}", {'kind': 'match', 'text': json.dumps({
                    k: item.get(k) for k in ('description', 'mandatory', 'outcome', 'reason', 'evidence', 'gap',
                                             'gapDetail', 'basis', 'basisDetail', 'evidenceKind') if item.get(k) is not None
                }, ensure_ascii=False)}))
        reference = result.get('reference') if isinstance(result.get('reference'), dict) else {}
        target = matching.get('target') or reference.get('title')
        return items, target if isinstance(target, str) and target else 'Kết quả đối chiếu'

    def _github(self, alias, job_id, args):
        raw = self.github_store.rpc('advisor_builder_project_evidence', p_user_id=self.user, p_job_id=job_id)
        wanted = args.get('repository').lower() if isinstance(args.get('repository'), str) else ''
        items, names = [], []
        for repo in raw.get('repos') or []:
            if not isinstance(repo, dict) or repo.get('state') != 'COMPLETED':
                continue
            name = str(repo.get('name') or '')
            if wanted and wanted not in name.lower():
                continue
            names.append(name)
            key = f"gh:{alias}:{repo.get('repositoryId')}"
            project = repo.get('project') if isinstance(repo.get('project'), dict) else {}
            if isinstance(project.get('description'), str) and project['description'].strip():
                items.append((f'{key}:project', {'kind': 'github', 'text': f"Repository {name} README: {project['description'][:1400]}"}))
            resources = project_resources(repo)
            if resources['items']:
                text = '; '.join(f"{item['name']} ({', '.join(e.get('route') or e.get('path', '') for e in item['evidence'])})"
                                 for item in resources['items'])
                items.append((f'{key}:resources', {'kind': 'github', 'text': f'Repository {name} functional areas (HTTP routes/controllers): {text}'}))
            for skill, entry in project_applications(repo).items():
                text = '; '.join(f"{area['name']} ({', '.join(e.get('path', '') for e in area['evidence'])})" for area in entry['areas'])
                items.append((f'{key}:app:{skill}', {'kind': 'github', 'text': f"Repository {name}: {skill} applied for {entry['role']} in: {text}"}))
            skills = [f"{f['skill']} - {LEVEL_TEXT.get(f.get('level'), 'unknown level')}"
                      for f in project_findings(repo) if isinstance(f.get('skill'), str)]
            if skills:
                items.append((f'{key}:skills', {'kind': 'github', 'text': f"Repository {name} detected skills: {'; '.join(dict.fromkeys(skills))}"}))
        return items, ', '.join(names) or 'GitHub'
