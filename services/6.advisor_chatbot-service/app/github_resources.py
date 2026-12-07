"""Functional areas (API resources) of a repository, each traced to a file or route at the pinned SHA.

Names come only from route strings and controller/router file names; nothing is inferred
from prose or generated. The Builder may show these names to the model as labels.
"""
import re

MAX_RESOURCES = 20
MAX_EVIDENCE = 3
# Path segments that name structure, not a business resource.
GENERIC = {
    'api', 'apis', 'app', 'apps', 'v', 'index', 'main', 'base', 'root', 'home', 'common', 'core', 'shared',
    'util', 'utils', 'helper', 'helpers', 'lib', 'src', 'server', 'client', 'route', 'routes', 'router',
    'routers', 'controller', 'controllers', 'endpoint', 'endpoints', 'handler', 'handlers', 'view', 'views',
    'resource', 'resources', 'rest', 'web', 'http', 'health', 'healthz', 'ready', 'status', 'docs', 'swagger',
    'openapi', 'static', 'public', 'assets', 'test', 'tests', 'spec', 'mock', 'mocks', 'config', 'error',
    'errors', 'abstract', 'default', 'generic', 'crud', 'internal', 'urls', 'url', 'init', 'module', 'modules',
    # Demo/sample endpoints from labs and tutorials are not functional areas of a product.
    'hello', 'hi', 'ping', 'pong', 'demo', 'sample', 'samples', 'example', 'examples', 'greeting', 'greetings',
    'welcome', 'call', 'foo', 'bar', 'baz', 'info', 'echo', 'dummy', 'temp', 'tmp', 'playground',
}
ADMIN = {'admin', 'admins', 'administrator', 'dashboard', 'backoffice', 'management', 'manage'}
# CamelCase suffix (TourController.java) or an explicit separator (booking.controller.ts, payment-routes.js);
# a bare suffix inside a word ("review") is not a match.
CONTROLLER_FILE = re.compile(
    r'(?:^|/)(?:(?P<camel>[A-Za-z][A-Za-z0-9]*?)(?:Controller|Router|Routes?|Endpoints?|Resource|Handler|Api|ViewSet)'
    r'|(?P<name>[A-Za-z][A-Za-z0-9_-]*?)[._-](?:controller|router|routes?|endpoints?|api|resource|handler))'
    r'\.(?:py|js|jsx|ts|tsx|java)$')
ROUTE_DIR = re.compile(r'(?:^|/)(?:controllers?|routes?|routers?|endpoints?|api|resources|handlers)/'
                       r'(?:[A-Za-z0-9_-]+/)*(?P<name>[A-Za-z][A-Za-z0-9_-]*)\.(?:py|js|jsx|ts|tsx|java)$', re.I)
HTTP_ROUTE = re.compile(
    r'(?:@(?:Get|Post|Put|Patch|Delete|Request)Mapping\s*\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*'
    r'|@(?:\w+\.)?(?:get|post|put|patch|delete|api_route)\s*\(\s*'
    r'|\b(?:router|app|route|api|server)\.(?:get|post|put|patch|delete|all|route)\s*\(\s*'
    r'|@(?:Controller|RestController)\s*\(\s*(?:path\s*:\s*)?'
    r'|\bAPIRouter\s*\([^)]*?prefix\s*=\s*'
    r'|\b(?:app|router)\.use\s*\(\s*'
    r'|\b(?:path|re_path)\s*\(\s*r?)'
    r'["\'](?P<route>/?[A-Za-z0-9_\-/{}<>:.$]*)["\']')
CLASS_PREFIX = re.compile(r'@RequestMapping\s*\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*["\'](?P<route>/?[A-Za-z0-9_\-/{}]*)["\']')
HTTP_METHOD = re.compile(r'@(?:Get|Post|Put|Patch|Delete)Mapping|@\w+\.(?:get|post|put|patch|delete)\s*\('
                         r'|\b(?:router|app)\.(?:get|post|put|patch|delete)\s*\(')


def _words(value: str) -> str:
    value = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', value)
    return re.sub(r'[_\-.\s]+', ' ', value).strip().lower()


KEEP_PLURAL = {'news', 'analytics', 'series', 'statistics', 'settings', 'credentials', 'permissions', 'metrics'}


def singular(word: str) -> str:
    if word in KEEP_PLURAL:
        return word
    if len(word) > 4 and word.endswith('ies'):
        return word[:-3] + 'y'
    if len(word) > 4 and word.endswith(('ses', 'xes', 'ches', 'shes')):
        return word[:-2]
    if len(word) > 3 and word.endswith('s') and not word.endswith(('ss', 'us', 'is')):
        return word[:-1]
    return word


# Endpoint actions of the sign-in flow belong to one functional area: authentication.
AUTH_ACTIONS = {'auth', 'authentication', 'authenticate', 'login', 'logout', 'signin', 'signout', 'signup', 'register',
                'registration', 'refresh', 'token', 'tokens', 'verify', 'verification', 'password', 'forgot', 'reset',
                'otp', 'oauth', 'session', 'sessions', 'me'}
# Verbs and views of an endpoint, not the resource it serves.
ACTIONS = {'ask', 'confirm', 'summary', 'history', 'upload', 'download', 'search', 'list', 'detail', 'details', 'create',
           'update', 'delete', 'remove', 'add', 'edit', 'export', 'import', 'get', 'find', 'all', 'count', 'stats',
           'check', 'send', 'submit', 'callback', 'webhook', 'new', 'save', 'by', 'id', 'current', 'my'}


def resource_name(segment: str) -> str | None:
    """A business resource from one path/route/file segment, or None for structure and parameters."""
    if not segment or re.search(r'[{}<>:$*]', segment) or re.fullmatch(r'v\d+', segment, re.I):
        return None
    words = _words(segment).split()
    if not words or len(words) > 3:
        return None
    if any(w in AUTH_ACTIONS for w in words):
        return 'auth'
    words = [w for w in words if w not in GENERIC and w not in ACTIONS and len(w) > 2]
    if not words:
        return None
    if words[0] in ADMIN:
        # "admin" alone is the administration area; "AdminCoupon" is the coupon resource.
        if len(words) == 1:
            return 'admin'
        words = words[1:]
    words[-1] = singular(words[-1])
    name = ' '.join(words)
    return name if re.fullmatch(r'[a-z][a-z0-9 ]{1,30}', name) and name not in GENERIC else None


def route_resources(route: str) -> list[str]:
    """Resources named by a route: an admin prefix plus the first business segment."""
    found = []
    for segment in route.split('/'):
        name = resource_name(segment)
        if name and name not in found:
            found.append(name)
        if name and name != 'admin':
            break
    return found


def file_resource(path: str) -> str | None:
    match = CONTROLLER_FILE.search(path) or ROUTE_DIR.search(path)
    return resource_name(match.groupdict().get('camel') or match.group('name')) if match else None


def is_admin_path(path: str) -> bool:
    return any(part.lower() in ADMIN for part in path.split('/')[:-1]) or bool(re.search(r'(?:^|/)Admin[A-Z]', path))


def extract_resources(paths: list[str], texts: dict[str, str]) -> dict:
    """Resources with evidence, and whether HTTP method routes were seen (RESTful claims need them)."""
    evidence: dict[str, list[dict]] = {}

    def add(name, item):
        items = evidence.setdefault(name, [])
        if len(items) < MAX_EVIDENCE and item not in items:
            items.append(item)

    for path in paths:
        name = file_resource(path)
        if name:
            add(name, {'kind': 'file', 'path': path})
            if is_admin_path(path):
                add('admin', {'kind': 'file', 'path': path})
    http = False
    for path, text in texts.items():
        http = http or bool(HTTP_METHOD.search(text))
        # Spring: method mappings are relative to the class-level @RequestMapping prefix.
        body = re.search(r'\bclass\s+\w+', text)
        prefix = ''
        if path.endswith('.java') and body:
            head = CLASS_PREFIX.search(text[:body.start()])
            prefix = head.group('route').rstrip('/') if head else ''
        for match in HTTP_ROUTE.finditer(text):
            route = match.group('route')
            if prefix and body and match.start() > body.start():
                route = prefix + '/' + route.lstrip('/')
            for name in route_resources(route):
                add(name, {'kind': 'route', 'path': path, 'route': route[:120]})
    # Areas confirmed by both a controller/router file and a route come first.
    ranked = sorted(evidence.items(), key=lambda item: (-len({e['kind'] for e in item[1]}),
                                                         -sum(e['kind'] == 'route' for e in item[1]), -len(item[1]), item[0]))
    return {'httpRoutes': http, 'items': [{'name': name, 'evidence': items} for name, items in ranked[:MAX_RESOURCES]]}


def is_route_file(path: str) -> bool:
    """Files worth spending the read budget on to find resources."""
    return bool(CONTROLLER_FILE.search(path) or ROUTE_DIR.search(path) or re.search(r'(?:^|/)urls\.py$', path))
