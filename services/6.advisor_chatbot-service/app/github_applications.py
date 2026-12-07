"""Where a technology is applied in a repository: business areas traced to a file at the pinned SHA.

Wave 1 covers message brokers (RabbitMQ, Kafka: queue/exchange/topic names and consumer/producer
files) and databases (MySQL, PostgreSQL, MongoDB: entity/model/table names). Names come only from
identifiers in the code and go through the same normalizer as API resources; nothing is inferred
from prose. The Builder may show the names to the model as labels, never the paths or identifiers.
"""
import re

from app.github_evidence import TECH, USAGE
from app.github_resources import resource_name

MAX_AREAS = 8
MAX_EVIDENCE = 3
MESSAGING = ('rabbitmq', 'kafka')
RELATIONAL = ('mysql', 'postgresql')
DATABASES = RELATIONAL + ('mongodb',)
ROLES = {'rabbitmq': 'messaging', 'kafka': 'messaging', 'mysql': 'database', 'postgresql': 'database',
         'mongodb': 'database'}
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


def _ranked(found: list[tuple[str, dict]]) -> list[dict]:
    evidence: dict[str, list[dict]] = {}
    for name, item in found:
        items = evidence.setdefault(name, [])
        if len(items) < MAX_EVIDENCE and item not in items:
            items.append(item)
    ranked = sorted(evidence.items(), key=lambda pair: (-len({e['path'] for e in pair[1]}), -len(pair[1]), pair[0]))
    return [{'name': name, 'evidence': items} for name, items in ranked[:MAX_AREAS]]


def extract_applications(texts: dict[str, str], skills: set[str]) -> dict:
    """Per detected skill, its role and the areas it is applied to; skills without areas are left out.

    Relational areas (entities, tables) are attributed only when exactly one relational database is
    detected in the repository, since JPA/ORM code does not say which database it targets.
    """
    broker = {skill: [] for skill in MESSAGING}
    relational, document = [], []
    for path, text in texts.items():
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
    return result


def is_application_file(path: str) -> bool:
    """Files worth spending the read budget on to find where brokers and databases are applied."""
    return bool(BROKER_FILE.search(path) or path.lower().endswith('.sql') or
                re.search(r'(?:^|/)(?:entity|entities|model|models|domain|schema|schemas|migrations?)/[^/]+\.(?:java|js|ts|py)$'
                          r'|(?:^|/)models\.py$|(?:Entity|Model|Schema)\.(?:java|ts|js)$|\.(?:model|schema|entity)\.(?:js|ts)$'
                          r'|(?:Rabbit|Kafka|Amqp|Messaging)\w*Config\w*\.java$', path, re.I))
