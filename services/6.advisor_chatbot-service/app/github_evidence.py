"""Local, bounded evidence extraction. Source text never becomes model data."""
import ast
import hashlib
import json
import re

TECH = {
    'react': ('react',), 'typescript': ('typescript',), 'express': ('express',),
    'fastapi': ('fastapi',), 'django': ('django',), 'flask': ('flask',),
    'spring': ('spring-boot', 'springframework'), 'postgresql': ('pg', 'psycopg', 'postgresql'),
    'mysql': ('mysql', 'mysql2'), 'redis': ('redis', 'ioredis'),
    'mongodb': ('mongoose', 'mongodb', 'pymongo'), 'pytest': ('pytest',),
    'jest': ('jest',), 'vitest': ('vitest',), 'junit': ('junit',),
    'docker': ('docker',), 'python': ('python',), 'java': ('java',),
    'javascript': ('javascript',),
    'rabbitmq': ('rabbitmq', 'amqp', 'amqplib', 'amqp-connection-manager', 'spring-boot-starter-amqp', 'spring-rabbit',
                 'pika', 'aio_pika', 'aio-pika'),
    'kafka': ('kafka', 'kafkajs', 'spring-kafka', 'kafka-python', 'confluent_kafka', 'confluent-kafka', 'aiokafka'),
    'jwt': ('jwt', 'jsonwebtoken', 'jjwt', 'jjwt-api', 'pyjwt', 'python-jose', 'jose', 'flask-jwt-extended',
            'flask_jwt_extended', 'djangorestframework-simplejwt', 'rest_framework_simplejwt'),
    'spring-security': ('spring-boot-starter-security', 'spring-security-core', 'spring-security-config',
                        'springframework.security'),
    'socketio': ('socket.io', 'socketio', 'flask-socketio', 'flask_socketio', 'python-socketio'),
}
COMPOSE_FILE = re.compile(r'(?:^|/)(?:docker-)?compose(?:\.[\w-]+)?\.ya?ml$', re.I)
FEATURES = {'api': r'@(GetMapping|PostMapping|RequestMapping)|\.(get|post|put|delete)\s*\(|@\w+\.(get|post)\(',
            'testing': r'\b(describe|it|test)\s*\(|\bdef test_|@Test\b',
            'database': r'\b(execute|findOne|findMany|createQuery|save)\s*\(',
            'authentication': r'\b(jwt\.verify|verify_token|SecurityFilterChain|passport\.authenticate)\b',
            'caching': r'\b(redis|cache)\.(get|set|setex)\s*\('}
ROLES = {'mine', 'partial', 'unsure', 'notmine'}
# Framework code is used through annotations, routers and hooks rather than a call named after the
# package; these patterns mark real use (implementation). An import alone stays technology.
USAGE = {
    'spring': re.compile(r'@(?:RestController|Controller|Service|Repository|Component|Entity|Autowired|Configuration|'
                         r'SpringBootApplication|(?:Get|Post|Put|Patch|Delete|Request)Mapping)\b'),
    'express': re.compile(r'\bexpress\s*\(\s*\)|\bexpress\.Router\s*\(|\bRouter\s*\(\s*\)|'
                          r'\b(?:router|app)\.(?:get|post|put|patch|delete|use)\s*\('),
    'react': re.compile(r'\buse(?:State|Effect|Memo|Callback|Ref|Context|Reducer)\s*\(|\bcreateRoot\s*\(|ReactDOM\.render\s*\('),
    'mongodb': re.compile(r'\bmongoose\.(?:connect|model|Schema)\b|new\s+Schema\s*\('),
    'redis': re.compile(r'\bcreateClient\s*\(|new\s+Redis\s*\(|\bRedisTemplate\b'),
    'junit': re.compile(r'@Test\b'),
    'jest': re.compile(r'\b(?:describe|it|test)\s*\(\s*[\'"`]'),
    'vitest': re.compile(r'\b(?:describe|it|test)\s*\(\s*[\'"`]'),
    'rabbitmq': re.compile(r'@RabbitListener\b|\bRabbitTemplate\b|\.convertAndSend\s*\(|\bamqp\.connect\s*\('
                           r'|\.(?:assertQueue|assertExchange|sendToQueue|bindQueue)\s*\('
                           r'|\bnew\s+(?:Queue|TopicExchange|DirectExchange|FanoutExchange)\s*\(|\b(?:Queue|Exchange)Builder\.'
                           r'|\b(?:basic_publish|basic_consume|queue_declare|exchange_declare|declare_queue|declare_exchange)\s*\('),
    'kafka': re.compile(r'@KafkaListener\b|\bKafkaTemplate\b|\bnew\s+Kafka\s*\(|\bkafka\.(?:producer|consumer)\s*\('
                        r'|\bKafka(?:Producer|Consumer)\s*\(|\bTopicBuilder\.name\s*\('),
    'jwt': re.compile(r'\bjwt\.(?:sign|verify|decode|encode)\s*\(|\bJwts\.(?:builder|parser|parserBuilder)\s*\('
                      r'|\bcreate_access_token\s*\(|@jwt_required\b|\bget_jwt_identity\s*\(|\bJwtUtils?\b|\bJwtService\b'),
    'spring-security': re.compile(r'\bSecurityFilterChain\b|@EnableWebSecurity\b|\bOncePerRequestFilter\b|\bHttpSecurity\b'
                                  r'|@PreAuthorize\b|\bPasswordEncoder\b|\bUserDetailsService\b'),
    'socketio': re.compile(r'\bio\.on\s*\(\s*["\']connection["\']|\bio\.(?:to|of|emit)\s*\(|\bsocket\.(?:on|emit|join)\s*\('
                           r'|@socketio\.on\b|\bsocketio\.emit\s*\(|\bnew\s+Server\s*\(|\bSocketIO\s*\('),
}
# Closed purpose vocabulary: labels, never source text, are what a model may see.
PURPOSES = ('api', 'testing', 'database', 'authentication', 'caching', 'ui', 'containerization', 'messaging',
            'realtime', 'application_logic', 'dependency_declared')
DEFAULT_PURPOSE = {
    'react': 'ui', 'docker': 'containerization', 'pytest': 'testing', 'jest': 'testing',
    'vitest': 'testing', 'junit': 'testing', 'postgresql': 'database', 'mysql': 'database',
    'mongodb': 'database', 'redis': 'caching', 'express': 'api', 'fastapi': 'api',
    'django': 'api', 'flask': 'api', 'spring': 'api', 'python': 'application_logic',
    'java': 'application_logic', 'javascript': 'application_logic', 'typescript': 'application_logic',
    'rabbitmq': 'messaging', 'kafka': 'messaging', 'jwt': 'authentication', 'spring-security': 'authentication', 'socketio': 'realtime',
}
MAX_LOCATIONS = 5


def purposes(skill: str, locations: list[dict]) -> list[str]:
    """Purposes observed for one skill: feature rules in the same files, then its default role."""
    if skill in FEATURES:
        return [skill]
    found = [f for location in locations for f in location.get('features', []) if f in FEATURES]
    if all(location.get('level') == 'technology' for location in locations):
        # A dependency declaration proves presence only, not what it was used for.
        return ['dependency_declared']
    default = DEFAULT_PURPOSE.get(skill)
    ordered = list(dict.fromkeys(found + ([default] if default else [])))
    return ordered or ['application_logic']


def locations(findings: list[dict], changed: set[str] = frozenset()) -> dict[str, list[dict]]:
    """Per skill, the strongest files where it occurs and the feature rules matched in each file."""
    rank = {'technology': 0, 'implementation': 1, 'contribution': 2}
    features: dict[str, set[str]] = {}
    for item in findings:
        if item['skill'] in FEATURES:
            features.setdefault(item['path'], set()).add(item['skill'])
    best: dict[str, dict[str, dict]] = {}
    for item in findings:
        current = best.setdefault(item['skill'], {}).get(item['path'])
        if not current or rank[item['level']] > rank[current['level']]:
            best[item['skill']][item['path']] = {'path': item['path'], 'level': item['level'],
                'features': sorted(features.get(item['path'], set()) - {item['skill']})}
    return {skill: sorted(by_path.values(), key=lambda l: (-rank[l['level']], l['path'] not in changed, l['path']))[:MAX_LOCATIONS]
            for skill, by_path in best.items()}
SKIP = re.compile(r'(^|/)(node_modules|vendor|dist|build|target|\.git|__pycache__|generated|fixtures|examples)(/|$)|(?:\.min\.|lock$)', re.I)
SECRET = re.compile(r'https?://|[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:gh[pousr]_|github_pat_|AIza|sk-)[\w-]+|-----BEGIN|\b(password|secret|api[_ -]?key)\s*[:=]|[{};]|\b(import |def \w+\(|function\s*\()', re.I)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def extract(path: str, text: str, contributed: bool, fork=False):
    if SKIP.search(path) or 'generated' in text[:300].lower():
        return []
    ext = path.rsplit('.', 1)[-1].lower()
    name = path.rsplit('/', 1)[-1]
    if ext not in ('py', 'js', 'jsx', 'ts', 'tsx', 'java', 'json', 'xml', 'toml', 'txt', 'yml', 'yaml') and name != 'Dockerfile':
        return []
    found = set()
    manifest = name in ('package.json', 'requirements.txt', 'pyproject.toml', 'pom.xml', 'Dockerfile')
    if manifest:
        # Tokens are used only to select curated enum labels; never persisted as facts.
        tokens = set(re.findall(r'[a-z][a-z0-9_-]*', text.lower()))
        found.update((key, 'technology') for key, aliases in TECH.items() if tokens.intersection(aliases))
        # "socket.io" splits into two tokens; match the package name itself.
        if name == 'package.json' and re.search(r'"socket\.io(?:-client)?"\s*:', text):
            found.add(('socketio', 'technology'))
    if COMPOSE_FILE.search(path):
        # A compose file declares containers; where it is applied comes from its services.
        found.add(('docker', 'technology'))
    if ext == 'py':
        try:
            tree = ast.parse(text)
            imports = {}
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.update({a.asname or a.name.split('.')[0]: a.name.split('.')[0] for a in node.names})
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.update({a.asname or a.name: node.module.split('.')[0] for a in node.names})
            calls = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    root = node.func
                    while isinstance(root, ast.Attribute):
                        root = root.value
                    if isinstance(root, ast.Name):
                        calls.add(root.id)
            for key, aliases in TECH.items():
                names = {name for name, module in imports.items() if module in aliases}
                if names:
                    found.add((key, 'implementation' if names & calls else 'technology'))
        except (SyntaxError, ValueError, RecursionError):
            pass
    elif ext in ('js', 'jsx', 'ts', 'tsx', 'java'):
        for key, aliases in TECH.items():
            if any(re.search(r'(?:from\s*[\"\x27]|require\([\"\x27]|import\s+)[^\n;]*\b' + re.escape(alias) + r'\b', text) for alias in aliases):
                # Import alone is only technology presence. Detect a referenced call
                # conservatively; alias-heavy/bundled code may need human clarification.
                call = any(re.search(r'\b'+re.escape(alias)+r'\s*\(', text) for alias in aliases) or \
                    bool(key in USAGE and USAGE[key].search(text))
                found.add((key, 'implementation' if call else 'technology'))
    if ext in ('py', 'js', 'jsx', 'ts', 'tsx', 'java'):
        found.add(({'py': 'python', 'java': 'java', 'ts': 'typescript', 'tsx': 'typescript'}.get(ext, 'javascript'), 'implementation'))
        found.update((key, 'implementation') for key, pattern in FEATURES.items() if re.search(pattern, text))
    return [{'skill': skill, 'level': 'contribution' if contributed and not fork and level == 'implementation' else level,
             'path': path, 'fork': fork} for skill, level in sorted(found)]


def cv_segments(cv):
    return [{'id': str(i), 'text': s['text']} for i, s in enumerate(cv['data'].get('sourceSegments', [])[:100])
            if isinstance(s.get('text'), str) and 0 < len(s['text']) <= 1500 and not SECRET.search(s['text'])]


def preview(job, selections, segment_ids):
    available = {item['id']: item for repo in job['repos'] for item in repo.get('findings', [])}
    segments = {s['id']: s for s in cv_segments(job['cv'])}
    if not selections or len(selections) > 30 or len(segment_ids) > 20:
        raise ValueError('Invalid selection')
    facts = []
    for choice in selections:
        item = available[choice['id']]
        if choice['role'] not in ROLES or item['skill'] not in TECH.keys() | FEATURES.keys():
            raise ValueError('Invalid evidence')
        facts.append({'id': item['id'], 'skill': item['skill'], 'level': item['level'], 'role': choice['role']})
    # IDs are generated random opaque UUIDs, never repo-controlled source identifiers.
    payload = {'version': 1, 'facts': sorted(facts, key=lambda f: f['id']),
               'cv': [segments[key] for key in sorted(set(segment_ids))]}
    if len(canonical(payload)) > 18000:
        raise ValueError('Preview too large')
    return payload


def model_context(payload):
    sources = {f"github:{f['id']}": {'kind': 'github', 'text': canonical({k:v for k,v in f.items() if k!='id'})} for f in payload['facts']}
    sources.update({f"cv:{s['id']}": {'kind': 'cv', 'text': s['text']} for s in payload['cv']})
    return {'sources': sources, 'binding': {'kind': 'github'}, 'superseded': False, 'truncated': False}


def validate_suggestions(reply, payload, extra_sources=None):
    from app.pipeline import validate_reply
    context = model_context(payload)
    if extra_sources:
        context['sources'].update(extra_sources)
    value = validate_reply(reply, context['sources'])
    facts = {f"github:{f['id']}": f for f in payload['facts']}
    for block in value['blocks']:
        if block['kind'] == 'rewrite':
            cited = [facts[key] for key in block['citations'] if key in facts]
            if not cited or any(f['role'] not in ('mine', 'partial') or f['level'] == 'technology' for f in cited):
                raise ValueError('Role or implementation evidence required')
    value.update(sources=context['sources'], superseded=False)
    return value
