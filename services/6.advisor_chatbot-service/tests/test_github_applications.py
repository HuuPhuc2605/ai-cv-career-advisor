from app.github_applications import area_name, extract_applications, is_application_file, is_test_file
from app.github_evidence import extract

RABBIT_CONFIG = '''import org.springframework.amqp.core.Queue;
@Configuration
public class RabbitConfig {
  public static final String ORDER_QUEUE = "order.created.queue";
  public static final String NOTIFY_EXCHANGE = "notification.exchange";
  @Bean Queue paymentQueue() { return new Queue("payment-queue"); }
}'''
RABBIT_LISTENER = '''import org.springframework.amqp.rabbit.annotation.RabbitListener;
@Component
public class OrderConsumer {
  @RabbitListener(queues = RabbitConfig.ORDER_QUEUE)
  public void onOrder(String body) {}
}'''
KAFKA_JS = '''const { Kafka } = require('kafkajs');
const kafka = new Kafka({ clientId: 'shop', brokers: [process.env.BROKER] });
await consumer.subscribe({ topic: 'inventory-events' });
await producer.send({ topic: 'shipping.requested', messages });'''
ENTITY = '''import jakarta.persistence.*;
@Entity
@Table(name = "order_items")
public class OrderItem { @Id Long id; }'''
USER_ENTITY = '@Entity\npublic class User extends BaseEntity { }'
BASE_ENTITY = '@MappedSuperclass\npublic abstract class BaseEntity { }'
MONGOOSE = "const mongoose = require('mongoose');\nmodule.exports = mongoose.model('Review', reviewSchema);"


def test_broker_areas_come_from_queue_names_constants_and_consumer_files():
    value = extract_applications({'src/RabbitConfig.java': RABBIT_CONFIG, 'src/OrderConsumer.java': RABBIT_LISTENER},
                                 {'rabbitmq', 'spring'})
    assert set(value) == {'rabbitmq'} and value['rabbitmq']['role'] == 'messaging'
    names = [area['name'] for area in value['rabbitmq']['areas']]
    assert names[0] == 'order' and set(names) == {'order', 'notification', 'payment'}
    order = value['rabbitmq']['areas'][0]['evidence']
    assert {'kind': 'file', 'path': 'src/OrderConsumer.java'} in order
    assert any(e.get('detail') == 'order.created.queue' for e in order)


def test_kafka_topics_and_no_areas_for_an_undetected_skill():
    value = extract_applications({'src/events.js': KAFKA_JS}, {'kafka'})
    assert [a['name'] for a in value['kafka']['areas']] == ['inventory', 'shipping']
    assert extract_applications({'src/events.js': KAFKA_JS}, set()) == {}


def test_entities_belong_to_the_single_relational_database_only():
    texts = {'src/entity/OrderItem.java': ENTITY, 'src/entity/User.java': USER_ENTITY, 'src/entity/BaseEntity.java': BASE_ENTITY,
             'models/review.js': MONGOOSE}
    value = extract_applications(texts, {'mysql', 'mongodb'})
    assert value['mysql']['role'] == 'database'
    assert {a['name'] for a in value['mysql']['areas']} == {'order item', 'user'}
    assert [a['name'] for a in value['mongodb']['areas']] == ['review']
    # Two relational databases: JPA code does not say which one it targets.
    assert 'mysql' not in extract_applications(texts, {'mysql', 'postgresql'})


def test_sql_tables_need_a_sql_file_or_query_call():
    sql = 'CREATE TABLE IF NOT EXISTS bookings (id int);\nINSERT INTO tours VALUES (1);'
    assert {a['name'] for a in extract_applications({'db/schema.sql': sql}, {'postgresql'})['postgresql']['areas']} == {'booking', 'tour'}
    prose = 'from tours import x\n# Update FROM docs'
    assert extract_applications({'src/notes.py': prose}, {'postgresql'}) == {}


def test_area_names_skip_plumbing_words():
    assert area_name('order.created.queue') == 'order'
    assert area_name('NOTIFICATION_EXCHANGE') == 'notification'
    assert area_name('dlq.retry') is None and area_name('RabbitMQ') is None
    assert is_application_file('src/main/java/x/OrderConsumer.java') and is_application_file('db/V1__init.sql')
    assert is_application_file('src/models/order.model.ts') and not is_application_file('src/components/Button.tsx')


def test_broker_use_in_code_is_implementation():
    levels = {f['skill']: f['level'] for f in extract('src/OrderConsumer.java', RABBIT_LISTENER, False)}
    assert levels['rabbitmq'] == 'implementation'
    levels = {f['skill']: f['level'] for f in extract('src/events.js', KAFKA_JS, False)}
    assert levels['kafka'] == 'implementation'
    manifest = {f['skill']: f['level'] for f in extract('pom.xml', '<artifactId>spring-boot-starter-amqp</artifactId>', False)}
    assert manifest['rabbitmq'] == 'technology'


CACHE_SERVICE = '''import org.springframework.data.redis.core.RedisTemplate;
@Service
public class ProductService {
  @Cacheable(value = "products") public List<Product> all() { return repo.findAll(); }
  @CacheEvict(cacheNames = {"categories"}) public void reset() {}
  void keep(String id) { redisTemplate.opsForValue().set("session:" + id, "x"); }
}'''
REDIS_JS = "const redis = require('redis');\nconst client = redis.createClient();\nawait client.setEx(`cart:${userId}`, 60, body);\nawait client.get('otp:' + email);"
EXPRESS_ROUTES = '''const router = require('express').Router();
router.get('/orders', verifyToken, list);
router.post('/admin/coupons', [authMiddleware, isAdmin], create);
router.post('/auth/login', login);
router.get('/tours', list);'''
SECURITY = '''@EnableWebSecurity
public class SecurityConfig {
  SecurityFilterChain chain(HttpSecurity http) {
    http.authorizeHttpRequests(a -> a.requestMatchers("/api/auth/**").permitAll()
        .requestMatchers("/api/bookings/**", "/api/payments/**").authenticated()
        .requestMatchers("/api/admin/**").hasRole("ADMIN"));
  }
}'''
APP_TSX = '''import { BrowserRouter, Route } from 'react-router-dom';
export default () => <BrowserRouter><Route path="/tours" element={<Tours/>} /><Route path="/checkout/:id" element={<Checkout/>} />
<Route path="*" element={<NotFound/>} /></BrowserRouter>;'''


def test_redis_areas_come_from_cache_names_and_key_prefixes():
    value = extract_applications({'src/ProductService.java': CACHE_SERVICE, 'src/cart.js': REDIS_JS}, {'redis'})
    assert value['redis']['role'] == 'caching'
    assert {a['name'] for a in value['redis']['areas']} == {'product', 'category', 'auth', 'cart'}  # session/otp keys are the sign-in area
    # Key prefixes need a Redis client in the same file.
    assert extract_applications({'src/map.js': "cache.get('cart:' + id)"}, {'redis'}) == {}


def test_protected_routes_belong_to_jwt_first_and_exclude_the_sign_in_area():
    value = extract_applications({'routes/index.js': EXPRESS_ROUTES}, {'jwt', 'express'})
    assert value['jwt']['role'] == 'authentication'
    assert {a['name'] for a in value['jwt']['areas']} == {'order', 'admin', 'coupon'}
    spring = extract_applications({'src/SecurityConfig.java': SECURITY}, {'spring-security'})
    assert {a['name'] for a in spring['spring-security']['areas']} == {'booking', 'payment', 'admin'}
    both = extract_applications({'src/SecurityConfig.java': SECURITY}, {'spring-security', 'jwt'})
    assert set(both) == {'jwt'}


def test_react_areas_come_from_pages_and_router_paths():
    paths = ['src/pages/TourList.tsx', 'src/pages/booking/index.tsx', 'src/pages/Home.tsx', 'src/pages/NotFound.tsx',
             'src/pages/admin/Dashboard.tsx', 'src/components/Button.tsx']
    value = extract_applications({'src/App.tsx': APP_TSX}, {'react'}, paths)
    names = {a['name'] for a in value['react']['areas']}
    assert names == {'tour', 'booking', 'admin', 'checkout'}
    assert extract_applications({}, {'react'}, ['src/components/Button.tsx']) == {}
    assert is_application_file('src/App.tsx') and is_application_file('src/middleware/auth.js')


def test_jwt_and_spring_security_use_is_implementation():
    levels = {f['skill']: f['level'] for f in extract('src/auth.js', "const jwt = require('jsonwebtoken');\njwt.sign(p, k);", False)}
    assert levels['jwt'] == 'implementation'
    levels = {f['skill']: f['level'] for f in extract('src/SecurityConfig.java', 'import org.springframework.security.config.annotation.web.builders.HttpSecurity;\n' + SECURITY, False)}
    assert levels['spring-security'] == 'implementation'
    manifest = {f['skill']: f['level'] for f in extract('pom.xml', '<artifactId>spring-boot-starter-security</artifactId>', False)}
    assert manifest['spring-security'] == 'technology'


COMPOSE = '''version: "3.9"
services:
  user-service:
    build: ./user-service
    depends_on: [mysql-db]
  order-service:
    build: ./order-service
  api-gateway:
    image: gateway
  mysql-db:
    image: mysql:8
  rabbitmq:
    image: rabbitmq:3
volumes:
  data: {}
'''
SOCKET_SERVER = '''const { Server } = require('socket.io');
const io = new Server(http);
io.on('connection', socket => {
  socket.on('chat:message', send);
  socket.on('disconnect', bye);
  io.to(room).emit('notification', body);
});
io.of('/tracking');'''


def test_test_file_names_name_what_the_tests_cover_per_runner():
    paths = ['src/test/java/x/OrderServiceTest.java', 'src/test/java/x/PaymentControllerIT.java',
             'src/test/java/x/ApplicationTests.java', 'web/src/booking.controller.spec.ts', 'web/src/__tests__/Cart.tsx',
             'tests/test_refund.py', 'tests/conftest.py', 'src/Order.java']
    value = extract_applications({}, {'junit', 'jest', 'pytest'}, paths)
    assert value['junit']['role'] == 'testing'
    assert {a['name'] for a in value['junit']['areas']} == {'order', 'payment'}
    assert {a['name'] for a in value['jest']['areas']} == {'booking', 'cart'}
    assert [a['name'] for a in value['pytest']['areas']] == ['refund']
    both = extract_applications({'web/src/booking.controller.spec.ts': "import { it } from 'vitest'"}, {'jest', 'vitest'},
                                ['web/src/booking.controller.spec.ts', 'web/src/cart.test.js'])
    assert [a['name'] for a in both['vitest']['areas']] == ['booking'] and [a['name'] for a in both['jest']['areas']] == ['cart']
    assert is_test_file('src/test/java/x/OrderServiceTest.java') and not is_test_file('src/Order.java')


def test_compose_services_and_dockerfile_folders_skip_infrastructure():
    value = extract_applications({'docker-compose.yml': COMPOSE}, {'docker'},
                                 ['docker-compose.yml', 'user-service/Dockerfile', 'services/3.payment-service/Dockerfile', 'Dockerfile',
                                  'nginx/Dockerfile'])
    assert value['docker']['role'] == 'containerization'
    assert {a['name'] for a in value['docker']['areas']} == {'user', 'order', 'gateway', 'payment'}
    assert extract('docker-compose.yml', COMPOSE, False) == [{'skill': 'docker', 'level': 'technology', 'path': 'docker-compose.yml', 'fork': False}]


def test_socket_events_and_namespaces_name_realtime_areas():
    value = extract_applications({'src/socket.js': SOCKET_SERVER}, {'socketio'})
    assert value['socketio']['role'] == 'realtime'
    assert {a['name'] for a in value['socketio']['areas']} == {'chat', 'notification', 'tracking'}
    levels = {f['skill']: f['level'] for f in extract('src/socket.js', SOCKET_SERVER, False)}
    assert levels['socketio'] == 'implementation'
    manifest = {f['skill'] for f in extract('package.json', '{"dependencies": {"socket.io": "^4.7.0"}}', False)}
    assert 'socketio' in manifest
