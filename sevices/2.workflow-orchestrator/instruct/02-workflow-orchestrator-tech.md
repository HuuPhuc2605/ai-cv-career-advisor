# Workflow Orchestrator — Tech

> **Service:** Workflow Orchestrator  
> **Stack:** Java 17 + Spring Boot 3.2 + Spring StateMachine + Spring AMQP + PostgreSQL + Redis

---

## 1. Tech Stack

| Layer               | Technology               | Version  | Lý do chọn                                  |
| ------------------- | ------------------------ | -------- | ------------------------------------------- |
| Language            | Java                     | 17 (LTS) | Strong typing, phù hợp State Machine        |
| Framework           | Spring Boot              | 3.2.x    | Ecosystem phong phú, tích hợp tốt           |
| State Machine       | Spring StateMachine      | 3.2.x    | Framework mature cho state transitions      |
| Message Broker      | RabbitMQ                 | 3.12+    | Hỗ trợ DLQ, routing linh hoạt               |
| AMQP Client         | Spring AMQP              | 3.2.x    | Tích hợp với Spring Boot                    |
| Database            | PostgreSQL               | 15+      | ACID, JSONB, phù hợp cho workflow state     |
| ORM                 | Spring Data JPA          | 3.2.x    | Repository pattern, transaction             |
| Cache (Idempotency) | Redis                    | 7.x      | Fast key-value cho idempotency check        |
| WebSocket           | Spring WebSocket         | 3.2.x    | Thông báo real-time cho client              |
| Migration           | Flyway                   | 10.x     | Version control cho DB schema               |
| Logging             | SLF4J + Logback          | -        | Structured logging                          |
| Metrics             | Micrometer + Prometheus  | -        | Observability                               |
| Testing             | JUnit 5 + Testcontainers | -        | Integration test với RabbitMQ/Postgres thật |
| Build Tool          | Maven                    | 3.9+     | Dependency management                       |
| Container           | Docker + Docker Compose  | -        | Local dev environment                       |

---

## 2. Giao tiếp & Convention

### 2.1. Sync (Entry Point)

- **Protocol:** REST JSON
- **Endpoint:** `/internal/workflows`, `/api/workflows/*`, `/api/admin/workflows/*`
- **Auth:** JWT (từ API Gateway), `@PreAuthorize` cho Admin endpoints
- **Response wrapper:** `ApiResponse<T>` thống nhất
- **Timestamp:** ISO 8601 (`2026-10-02T10:00:00Z`)
- **HTTP Status:**
  - `200` OK — success
  - `202` Accepted — start workflow
  - `400` Bad Request — validation error
  - `404` Not Found — workflow không tồn tại
  - `409` Conflict — workflow đã kết thúc
  - `500` Internal Server Error

### 2.2. Async (Internal)

- **Protocol:** AMQP (RabbitMQ)
- **Message format:** JSON
- **Correlation:** `taskId` là routing key chính
- **Idempotency:** Redis key `{taskId}:{step}` TTL 24h
- **Dead Letter:** Message fail 3 lần → `dlq.workflow`
- **Manual ACK:** Chỉ ACK sau khi xử lý thành công

### 2.3. Không dùng REST đồng bộ nội bộ

- ❌ KHÔNG gọi HTTP sync tới Document Parser / Matcher
- ❌ KHÔNG dùng gRPC (overkill cho đồ án)
- ✅ CHỈ dùng RabbitMQ cho internal communication

---

## 3. Maven Dependencies (`pom.xml`)

```xml
<dependencies>
    <!-- Spring Boot Starters -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-websocket</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.statemachine</groupId>
        <artifactId>spring-statemachine-starter</artifactId>
        <version>3.2.0</version>
    </dependency>

    <!-- Database -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-core</artifactId>
    </dependency>

    <!-- Lombok -->
    <dependency>
        <groupId>org.projectlombok</groupId>
        <artifactId>lombok</artifactId>
        <optional>true</optional>
    </dependency>

    <!-- Metrics -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <!-- Testing -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```
