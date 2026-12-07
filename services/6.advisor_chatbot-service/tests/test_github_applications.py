from app.github_applications import area_name, extract_applications, is_application_file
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
    assert is_application_file('src/models/order.model.ts') and not is_application_file('src/App.tsx')


def test_broker_use_in_code_is_implementation():
    levels = {f['skill']: f['level'] for f in extract('src/OrderConsumer.java', RABBIT_LISTENER, False)}
    assert levels['rabbitmq'] == 'implementation'
    levels = {f['skill']: f['level'] for f in extract('src/events.js', KAFKA_JS, False)}
    assert levels['kafka'] == 'implementation'
    manifest = {f['skill']: f['level'] for f in extract('pom.xml', '<artifactId>spring-boot-starter-amqp</artifactId>', False)}
    assert manifest['rabbitmq'] == 'technology'
