"""Where a technology is applied in a repository: business areas traced to a file at the pinned SHA.

Wave 1 covers message brokers (RabbitMQ, Kafka: queue/exchange/topic names and consumer/producer
files) and databases (MySQL, PostgreSQL, MongoDB: entity/model/table names). Wave 2 adds caching
(Redis: cache names, key prefixes), authentication (JWT, Spring Security: protected routes and
controllers) and UI (React: page files and router paths). Wave 3 adds testing (test file names per
runner), containerization (compose services, folders with a Dockerfile) and realtime (Socket.IO events). Names come only from
identifiers in the code and go through the same normalizer as API resources; nothing is inferred
from prose. The Builder may show the names to the model as labels, never the paths or identifiers.
"""
import re

from app.github_evidence import COMPOSE_FILE, TECH, USAGE
from app.github_resources import HTTP_ROUTE, file_resource, resource_name, route_resources

MAX_AREAS = 8
MAX_EVIDENCE = 3
MESSAGING = ('rabbitmq', 'kafka')
RELATIONAL = ('mysql', 'postgresql')
DATABASES = RELATIONAL + ('mongodb',)
# Wave 2: caching (Redis), authentication (JWT, Spring Security) and UI (React).
AUTHENTICATION = ('jwt', 'spring-security')
ROLES = {'rabbitmq': 'messaging', 'kafka': 'messaging', 'mysql': 'database', 'postgresql': 'database',
         'mongodb': 'database', 'redis': 'caching', 'jwt': 'authentication', 'spring-security': 'authentication',
         'react': 'ui', 'junit': 'testing', 'jest': 'testing', 'vitest': 'testing', 'pytest': 'testing',
         'docker': 'containerization', 'socketio': 'realtime'}
# Roles whose areas come from the technology's own calls/annotations/config in files that were read;
# only these may raise a declared dependency to implementation. Protected routes, page files and test
# file names (paths only) do not.
CODE_ROLES = {'messaging', 'database', 'caching', 'containerization', 'realtime'}
# Words of a queue/topic/entity identifier that name the plumbing, not the business area.
NOISE = {'queue', 'queues', 'exchange', 'exchanges', 'topic', 'topics', 'event', 'events', 'message', 'messages', 'msg',
         'created', 'updated', 'deleted', 'completed', 'failed', 'success', 'succeeded', 'requested', 'processed',
         'dlq', 'dlx', 'dead', 'letter', 'retry', 'routing', 'key', 'keys', 'binding', 'consumer', 'producer',
         'listener', 'publisher', 'subscriber', 'request', 'response', 'reply', 'direct', 'fanout', 'amq', 'rabbit',
         'kafka', 'entity', 'entities', 'model', 'models', 'dto', 'table', 'tables', 'schema', 'schemas', 'document',
         'documents', 'collection', 'repository', 'record', 'records', 'tbl', 'abstract', 'base', 'audit', 'auditable',
         'migration', 'migrations', 'flyway', 'liquibase', 'sequence', 'sequences', 'test', 'tests', 'dual'}
IDENT = r'[A-Za-z][A-Za-z0-9_.:\-]{0,79}'
STRING = r'["\'`](' + IDENT + r')["\'`]'

# Queue/exchange/topic names in broker calls, annotations and declarations.
BROKER_NAMES = [re.compile(p) for p in (
    r'@(?:Rabbit|Kafka)Listener\s*\([^)]*?(?:queues|topics|queuesToDeclare)\s*=\s*\{?\s*' + STRING,
    r'\bnew\s+(?:Queue|TopicExchange|DirectExchange|FanoutExchange|HeadersExchange|NewTopic)\s*\(\s*' + STRING,
    r'\b(?:QueueBuilder\.(?:durable|nonDurable)|ExchangeBuilder\.\w+Exchange|TopicBuilder\.name)\s*\(\s*' + STRING,
    r'\.convertAndSend\s*\(\s*' + STRING + r'(?:\s*,\s*' + STRING + r')?',
    r'\.(?:assertQueue|assertExchange|sendToQueue|consume|bindQueue|publish)\s*\(\s*' + STRING,
    r'\b(?:queue_declare|basic_consume|basic_publish|declare_queue|declare_exchange|exchange_declare)\s*\([^)]*?'
    r'(?:queue|exchange|routing_key)\s*=\s*' + STRING,
    r'\b(?:declare_queue|declare_exchange)\s*\(\s*' + STRING,
    r'\b(?:topics?|topic_name)\s*[:=]\s*\[?\s*' + STRING,
    r'\bKafkaConsumer\s*\(\s*' + STRING,
    r'\b(?:kafkaTemplate|producer)\.send\s*\(\s*' + STRING,
)]
# Constants that hold a broker name: ORDER_QUEUE = "order.queue" (Java/JS/Python).
BROKER_CONSTANT = re.compile(r'\b(\w*(?:QUEUE|TOPIC|EXCHANGE|ROUTING_KEY)\w*)\s*[:=]\s*' + STRING)
# Constant references inside listener annotations: @RabbitListener(queues = RabbitConfig.ORDER_QUEUE).
BROKER_REFERENCE = re.compile(r'@(?:Rabbit|Kafka)Listener\s*\([^)]*?(?:queues|topics)\s*=\s*\{?\s*(?:\w+\.)*([A-Z][A-Z0-9_]+)\b')
BROKER_FILE = re.compile(r'(?:^|/)(?P<name>[A-Za-z][A-Za-z0-9]*?)(?:[._-]?(?:Consumer|Producer|Listener|Publisher|Subscriber|'
                         r'consumer|producer|listener|publisher|subscriber))\.(?:java|js|ts|py)$')

ENTITY = re.compile(r'@Entity\b[^{]*?\bclass\s+(\w+)', re.S)
TABLE = re.compile(r'@Table\s*\(\s*(?:name\s*=\s*)?' + STRING)
SPRING_DOCUMENT = re.compile(r'@Document\s*\(\s*(?:collection\s*=\s*)?' + STRING)
MONGOOSE_MODEL = re.compile(r'\b(?:mongoose\.)?model\s*(?:<[^>]*>)?\s*\(\s*' + STRING + r'\s*,')
SEQUELIZE = re.compile(r'\bsequelize\.define\s*\(\s*' + STRING)
TYPEORM = re.compile(r'@Entity\s*\(\s*(?:' + STRING + r')?[^)]*\)\s*(?:export\s+)?class\s+(\w+)')
SQLALCHEMY = re.compile(r'__tablename__\s*=\s*' + STRING)
DJANGO = re.compile(r'\bclass\s+(\w+)\s*\(\s*models\.Model\s*\)')
SQL_TABLE = re.compile(r'\b(?:CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?|INSERT\s+INTO|UPDATE|FROM|JOIN)\s+[`"]?(?:\w+\.)?'
                       r'([A-Za-z_][A-Za-z0-9_]{1,40})[`"]?')

# Redis: Spring cache names and the prefix of keys written/read through a Redis client.
CACHE_NAME = re.compile(r'@(?:Cacheable|CacheEvict|CachePut)\s*\(\s*(?:(?:value|cacheNames)\s*=\s*)?\{?\s*' + STRING)
CACHE_KEY = re.compile(r'\.(?:get|set|setex|setEx|getex|hset|hSet|hget|hGet|hgetall|hGetAll|hmset|del|expire|incr|incrBy|'
                       r'lpush|lPush|rpush|rPush|sadd|sAdd|zadd|zAdd|exists)\s*\(\s*f?["\'`]([A-Za-z][A-Za-z0-9_\-]*)[:._]')
REDIS_CLIENT = re.compile(r'\b(?:redis|ioredis|Redis|RedisTemplate|StringRedisTemplate|redisTemplate|redisClient)\b')

# Authentication: routes and controllers behind an auth middleware, guard or security rule.
PROTECT = r'\w*(?:[Aa]uth|[Vv]erify|[Pp]rotect|[Jj]wt|JWT|[Gg]uard|requireLogin|isLoggedIn|[Aa]uthenticate)\w*'
EXPRESS_PROTECTED = re.compile(r'\b(?:router|app)\.(?:get|post|put|patch|delete|all|use)\s*\(\s*["\'`](/?[A-Za-z0-9_\-/{}:]*)'
                               r'["\'`]\s*,\s*\[?\s*' + PROTECT + r'\b')
SPRING_MATCHERS = re.compile(r'(?:requestMatchers|antMatchers|mvcMatchers)\s*\(([^)]*)\)\s*\.\s*'
                             r'(?:hasRole|hasAnyRole|hasAuthority|hasAnyAuthority|authenticated)\b')
QUOTED_PATH = re.compile(r'["\'](/[^"\']*)["\']')
PROTECTED_FILE = re.compile(r'@PreAuthorize\b|@Secured\b|@RolesAllowed\b|@UseGuards\s*\(|@login_required\b|@jwt_required\b'
                            r'|Depends\s*\(\s*\w*(?:current_user|auth|verify|token)\w*'
                            r'|\b(?:router|app)\.use\s*\(\s*' + PROTECT + r'\s*[,)]')

# React: page/screen files and react-router paths.
PAGE_FILE = re.compile(r'(?:^|/)(?:pages|views|screens)/(?:(?P<dir>[A-Za-z][A-Za-z0-9_-]*)/index'
                       r'|(?:[A-Za-z0-9_-]+/)*(?P<name>[A-Za-z][A-Za-z0-9_-]*))\.(?:jsx|tsx)$')
NEXT_PAGE = re.compile(r'(?:^|/)app/(?:[^/]+/)*(?P<seg>[a-z][a-z0-9_-]*)/page\.(?:jsx|tsx|js|ts)$')
ROUTER_PATH = re.compile(r'<Route\b[^>]*?\bpath\s*=\s*\{?\s*["\'`](/?[A-Za-z0-9_\-/:*]*)["\'`]'
                         r'|\bpath\s*:\s*["\'`](/?[A-Za-z0-9_\-/:*]*)["\'`]')
UI_NOISE = {'page', 'pages', 'screen', 'screens', 'view', 'views', 'list', 'detail', 'details', 'form', 'container',
            'component', 'layout', 'index', 'not', 'found', 'notfound', 'error', 'app', 'main', 'home', 'landing',
            'root', 'loading', 'unauthorized', 'forbidden', 'route', 'routes', 'router', 'private', 'public', 'protected'}

# Wave 3. Testing: test file names (OrderServiceTest.java, booking.controller.spec.ts, test_payment.py).
TEST_FILE = re.compile(r'(?:^|/)(?P<java>[A-Z][A-Za-z0-9]*?)(?:Tests?|IT|Spec)\.java$'
                       r'|(?:^|/)test_(?P<py>[a-z][a-z0-9_]*)\.py$|(?:^|/)(?P<py2>[a-z][a-z0-9_]*)_test\.py$'
                       r'|(?:^|/)(?P<js>[A-Za-z][A-Za-z0-9_-]*?)(?:\.[a-z]+)?\.(?:test|spec)\.(?:js|jsx|ts|tsx)$'
                       r'|(?:^|/)__tests__/(?:[^/]+/)*(?P<jsdir>[A-Za-z][A-Za-z0-9_-]*)\.(?:js|jsx|ts|tsx)$')
TEST_NOISE = {'test', 'tests', 'spec', 'it', 'integration', 'unit', 'e2e', 'service', 'services', 'controller', 'controllers',
              'repository', 'repositories', 'impl', 'util', 'utils', 'helper', 'helpers', 'application', 'app', 'context',
              'loads', 'smoke', 'main', 'setup', 'config', 'mock', 'mocks', 'fixture', 'fixtures', 'conftest', 'handler',
              'handlers', 'api', 'route', 'routes', 'router', 'component', 'components', 'hook', 'hooks', 'store', 'slice',
              'reducer', 'model', 'models', 'entity', 'dto', 'mapper', 'int', 'basic', 'simple', 'sample', 'example', 'index'}
# Containers: services that are infrastructure images, not the application's own parts.
INFRA = {'db', 'database', 'mysql', 'mariadb', 'postgres', 'postgresql', 'redis', 'rabbitmq', 'rabbit', 'kafka', 'zookeeper',
         'nginx', 'mongo', 'mongodb', 'adminer', 'phpmyadmin', 'pgadmin', 'elasticsearch', 'kibana', 'logstash', 'prometheus',
         'grafana', 'minio', 'mailhog', 'mailpit', 'traefik', 'keycloak', 'jaeger', 'zipkin', 'consul', 'vault', 'localstack',
         'sonarqube', 'jenkins', 'portainer', 'cache', 'broker', 'proxy', 'loki', 'otel', 'collector', 'mq', 'sql', 'pg',
         'memcached', 'etcd', 'selenium', 'cadvisor', 'redisinsight'}
# Realtime: Socket.IO event names and namespaces.
SOCKET_EVENT = re.compile(r'\b(?:socket|io|client|server|nsp|namespace|socketio)\.(?:on|emit|once)\s*\(\s*["\'`]('
                          + IDENT + r')["\'`]|\b(?:io|socket)\.to\s*\([^)]*\)\s*\.emit\s*\(\s*["\'`](' + IDENT + r')["\'`]'
                          r'|@socketio\.on\s*\(\s*["\'](' + IDENT + r')["\']')
SOCKET_NAMESPACE = re.compile(r'\bio\.of\s*\(\s*["\'`]/?(' + IDENT + r')["\'`]')
SOCKET_NOISE = {'connection', 'connect', 'disconnect', 'disconnecting', 'error', 'connect_error', 'join', 'leave', 'room',
                'rooms', 'typing', 'online', 'offline', 'ping', 'pong', 'reconnect', 'new', 'send', 'receive', 'emit',
                'update', 'updated', 'data', 'init', 'ready', 'close', 'open', 'status'}


def area_name(identifier: str) -> str | None:
    """The business area of one identifier: the first segment that names something, not plumbing."""
    words = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', identifier)
    for segment in re.split(r'[._:\-\s/]+', words.strip()):
        if not segment or segment.lower() in NOISE:
            continue
        name = resource_name(segment)
        if name and name not in NOISE and name != 'admin':
            return name
    return None


def _entity_name(identifier: str) -> str | None:
    """Entity/table names keep compound words (OrderItem -> order item) but drop Entity/Model suffixes."""
    words = [w for w in re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', identifier).replace('_', ' ').split()
             if w.lower() not in NOISE]
    name = resource_name(''.join(w.capitalize() for w in words)) if words else None
    return name if name and name not in NOISE and name != 'admin' else None


def _broker_areas(path: str, text: str) -> list[tuple[str, dict]]:
    found = []
    constants = {m.group(1): m.group(2) for m in BROKER_CONSTANT.finditer(text)}
    for pattern in BROKER_NAMES:
        for match in pattern.finditer(text):
            for raw in (g for g in match.groups() if g):
                found.append((raw, {'kind': 'broker', 'path': path, 'detail': raw[:80]}))
    for raw in constants.values():
        found.append((raw, {'kind': 'broker', 'path': path, 'detail': raw[:80]}))
    for match in BROKER_REFERENCE.finditer(text):
        constant = match.group(1)
        found.append((constants.get(constant, constant), {'kind': 'broker', 'path': path, 'detail': constant[:80]}))
    file = BROKER_FILE.search(path)
    if file:
        found.append((file.group('name'), {'kind': 'file', 'path': path}))
    return [(name, evidence) for raw, evidence in found if (name := area_name(raw))]


def _database_areas(path: str, text: str) -> tuple[list[tuple[str, dict]], list[tuple[str, dict]]]:
    """(relational, document) areas named in one file."""
    relational, document = [], []
    tables = [m.group(1) for m in TABLE.finditer(text)]
    for match in ENTITY.finditer(text):
        relational.append((match.group(1), {'kind': 'entity', 'path': path, 'detail': match.group(1)[:80]}))
    for value in tables:
        relational.append((value, {'kind': 'table', 'path': path, 'detail': value[:80]}))
    for pattern in (SEQUELIZE, SQLALCHEMY, DJANGO):
        for match in pattern.finditer(text):
            relational.append((match.group(1), {'kind': 'entity', 'path': path, 'detail': match.group(1)[:80]}))
    for match in TYPEORM.finditer(text):
        value = match.group(1) or match.group(2)
        relational.append((value, {'kind': 'entity', 'path': path, 'detail': value[:80]}))
    if path.lower().endswith('.sql') or re.search(r'\.(?:query|execute)\s*\(', text):
        # Upper-case SQL keywords only: "from x import" in Python and prose stay out.
        for match in SQL_TABLE.finditer(text):
            relational.append((match.group(1), {'kind': 'table', 'path': path, 'detail': match.group(1)[:80]}))
    for pattern in (SPRING_DOCUMENT, MONGOOSE_MODEL):
        for match in pattern.finditer(text):
            document.append((match.group(1), {'kind': 'collection', 'path': path, 'detail': match.group(1)[:80]}))
    return ([(n, e) for raw, e in relational if (n := _entity_name(raw))],
            [(n, e) for raw, e in document if (n := _entity_name(raw))])


def _test_name(identifier: str) -> str | None:
    words = [w for w in re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', identifier).replace('_', ' ').replace('-', ' ').replace('.', ' ').split()
             if w.lower() not in TEST_NOISE]
    name = resource_name(''.join(w.capitalize() for w in words)) if words else None
    return name if name and name not in TEST_NOISE else None


def _test_skill(path: str, skills: set[str], texts: dict[str, str]) -> str | None:
    if path.endswith('.java'):
        return 'junit' if 'junit' in skills else None
    if path.endswith('.py'):
        return 'pytest' if 'pytest' in skills else None
    runners = [skill for skill in ('vitest', 'jest') if skill in skills]
    if len(runners) == 2:
        return 'vitest' if re.search(r'from\s+["\']vitest["\']', texts.get(path, '')) else 'jest'
    return runners[0] if runners else None


def _test_areas(paths, skills: set[str], texts: dict[str, str]) -> dict[str, list[tuple[str, dict]]]:
    """What the tests cover, per test runner, from test file names (OrderServiceTest -> order)."""
    found: dict[str, list[tuple[str, dict]]] = {}
    for path in paths:
        match = TEST_FILE.search(path)
        skill = _test_skill(path, skills, texts) if match else None
        name = _test_name(next(g for g in match.groups() if g)) if skill else None
        if name:
            found.setdefault(skill, []).append((name, {'kind': 'test', 'path': path}))
    return found


def compose_services(text: str) -> list[str]:
    """Service names under the top-level ``services:`` key of a compose file (no YAML library needed)."""
    names, indent, inside = [], None, False
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        current = len(line) - len(line.lstrip())
        if current == 0:
            inside = line.rstrip() == 'services:'
            indent = None
            continue
        if inside:
            indent = current if indent is None else indent
            match = re.fullmatch(r'\s*["\']?([A-Za-z0-9][A-Za-z0-9_.-]*)["\']?\s*:\s*', line)
            if current == indent and match:
                names.append(match.group(1))
    return names


def _container_areas(paths, texts: dict[str, str]) -> list[tuple[str, dict]]:
    """Application services packaged as containers: compose services and folders with a Dockerfile."""
    found = []
    for path, text in texts.items():
        if COMPOSE_FILE.search(path):
            found += [(service, {'kind': 'service', 'path': path, 'detail': service[:80]}) for service in compose_services(text)]
    for path in paths:
        if path.rsplit('/', 1)[-1] == 'Dockerfile' and '/' in path:
            found.append((path.rsplit('/', 2)[-2], {'kind': 'file', 'path': path}))
    result = []
    for raw, evidence in found:
        parts = {p.lower() for p in re.split(r'[._:\-\s/]+', raw) if p}
        if parts & INFRA:
            continue
        name = area_name(raw)
        if name and name not in INFRA:
            result.append((name, evidence))
    return result


def _realtime_areas(path: str, text: str) -> list[tuple[str, dict]]:
    events = [next(g for g in m.groups() if g) for m in SOCKET_EVENT.finditer(text)]
    found = [(raw, {'kind': 'event', 'path': path, 'detail': raw[:80]}) for raw in events]
    found += [(m.group(1), {'kind': 'namespace', 'path': path, 'detail': m.group(1)[:80]}) for m in SOCKET_NAMESPACE.finditer(text)]
    return [(name, evidence) for raw, evidence in found
            if raw.lower() not in SOCKET_NOISE and (name := area_name(raw)) and name not in SOCKET_NOISE]


def _cache_areas(path: str, text: str) -> list[tuple[str, dict]]:
    found = [(m.group(1), {'kind': 'cache', 'path': path, 'detail': m.group(1)[:80]}) for m in CACHE_NAME.finditer(text)]
    if REDIS_CLIENT.search(text):
        found += [(m.group(1), {'kind': 'key', 'path': path, 'detail': m.group(1)[:80]}) for m in CACHE_KEY.finditer(text)]
    return [(name, evidence) for raw, evidence in found if (name := area_name(raw))]


def _protected_areas(path: str, text: str) -> list[tuple[str, dict]]:
    """Areas behind authentication; the sign-in area itself ('auth') is what protects them, not one of them."""
    found = []
    for match in EXPRESS_PROTECTED.finditer(text):
        found += [(n, {'kind': 'route', 'path': path, 'route': match.group(1)[:120]}) for n in route_resources(match.group(1))]
    for match in SPRING_MATCHERS.finditer(text):
        for route in QUOTED_PATH.findall(match.group(1)):
            found += [(n, {'kind': 'route', 'path': path, 'route': route[:120]}) for n in route_resources(route)]
    if PROTECTED_FILE.search(text):
        name = file_resource(path)
        if name:
            found.append((name, {'kind': 'file', 'path': path}))
        for match in HTTP_ROUTE.finditer(text):
            found += [(n, {'kind': 'route', 'path': path, 'route': match.group('route')[:120]})
                      for n in route_resources(match.group('route'))]
    return [(name, evidence) for name, evidence in found if name != 'auth']


def _ui_name(identifier: str) -> str | None:
    words = [w for w in re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', identifier).replace('_', ' ').replace('-', ' ').split()
             if w.lower() not in UI_NOISE]
    return resource_name(''.join(w.capitalize() for w in words)) if words else None


def _ui_areas(paths, texts: dict[str, str]) -> list[tuple[str, dict]]:
    found = []
    for path in paths:
        match = PAGE_FILE.search(path) or NEXT_PAGE.search(path)
        if match:
            raw = next(g for g in match.groups() if g)
            found.append((_ui_name(raw), {'kind': 'page', 'path': path}))
    for path, text in texts.items():
        if 'react-router' not in text and '<Route' not in text:
            continue
        for match in ROUTER_PATH.finditer(text):
            route = match.group(1) or match.group(2)
            found += [(n, {'kind': 'route', 'path': path, 'route': route[:120]})
                      for segment in route.split('/') if (n := _ui_name(segment))][:1]
    return [(name, evidence) for name, evidence in found if name]


def _ranked(found: list[tuple[str, dict]]) -> list[dict]:
    evidence: dict[str, list[dict]] = {}
    for name, item in found:
        items = evidence.setdefault(name, [])
        if len(items) < MAX_EVIDENCE and item not in items:
            items.append(item)
    ranked = sorted(evidence.items(), key=lambda pair: (-len({e['path'] for e in pair[1]}), -len(pair[1]), pair[0]))
    return [{'name': name, 'evidence': items} for name, items in ranked[:MAX_AREAS]]


def extract_applications(texts: dict[str, str], skills: set[str], paths=()) -> dict:
    """Per detected skill, its role and the areas it is applied to; skills without areas are left out.

    Relational areas (entities, tables) are attributed only when exactly one relational database is
    detected in the repository, since JPA/ORM code does not say which database it targets. Protected
    areas go to JWT when the repository uses it, otherwise to Spring Security.
    """
    broker = {skill: [] for skill in MESSAGING}
    relational, document, cache, protected = [], [], [], []
    for path, text in texts.items():
        cache.extend(_cache_areas(path, text))
        protected.extend(_protected_areas(path, text))
        for skill in MESSAGING:
            # Broker calls in a file that also names the client library (import/package), so a
            # home-made Queue class or a "topic:" key elsewhere does not count.
            if USAGE[skill].search(text) and any(re.search(r'\b' + re.escape(a) + r'\b', text) for a in TECH[skill]):
                broker[skill].extend(_broker_areas(path, text))
        rel, doc = _database_areas(path, text)
        relational.extend(rel)
        document.extend(doc)
    result = {}
    for skill in MESSAGING:
        if skill in skills and broker[skill]:
            result[skill] = {'role': ROLES[skill], 'areas': _ranked(broker[skill])}
    databases = [skill for skill in RELATIONAL if skill in skills]
    if len(databases) == 1 and relational:
        result[databases[0]] = {'role': 'database', 'areas': _ranked(relational)}
    if 'mongodb' in skills and document:
        result['mongodb'] = {'role': 'database', 'areas': _ranked(document)}
    if 'redis' in skills and cache:
        result['redis'] = {'role': 'caching', 'areas': _ranked(cache)}
    guard = next((skill for skill in AUTHENTICATION if skill in skills), None)
    if guard and protected:
        result[guard] = {'role': 'authentication', 'areas': _ranked(protected)}
    if 'react' in skills:
        pages = _ui_areas(paths, texts)
        if pages:
            result['react'] = {'role': 'ui', 'areas': _ranked(pages)}
    for skill, found in _test_areas(paths, skills, texts).items():
        result[skill] = {'role': 'testing', 'areas': _ranked(found)}
    if 'docker' in skills:
        containers = _container_areas(paths, texts)
        if containers:
            result['docker'] = {'role': 'containerization', 'areas': _ranked(containers)}
    if 'socketio' in skills:
        events = [item for path, text in texts.items() if USAGE['socketio'].search(text) for item in _realtime_areas(path, text)]
        if events:
            result['socketio'] = {'role': 'realtime', 'areas': _ranked(events)}
    return result


def is_test_file(path: str) -> bool:
    """Test files are read after application files, so runner use (@Test, describe) is seen."""
    return bool(TEST_FILE.search(path))


def is_application_file(path: str) -> bool:
    """Files worth spending the read budget on to find where brokers and databases are applied."""
    return bool(BROKER_FILE.search(path) or path.lower().endswith('.sql') or COMPOSE_FILE.search(path) or
                re.search(r'(?:^|/)(?:entity|entities|model|models|domain|schema|schemas|migrations?)/[^/]+\.(?:java|js|ts|py)$'
                          r'|(?:^|/)models\.py$|(?:Entity|Model|Schema)\.(?:java|ts|js)$|\.(?:model|schema|entity)\.(?:js|ts)$'
                          r'|(?:Rabbit|Kafka|Amqp|Messaging|Redis|Cache|Security|WebSecurity)\w*Config\w*\.java$'
                          r'|(?:^|/)middlewares?/[^/]+\.(?:js|ts)$|(?:^|/)(?:auth|jwt)[\w.-]*\.(?:js|ts|py)$'
                          r'|(?:^|/)(?:App|router|routes)\.(?:jsx|tsx)$|(?:Cache|Redis)\w*\.(?:java|js|ts|py)$', path, re.I))
