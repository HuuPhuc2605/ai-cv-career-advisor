FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /build
COPY services/2.workflow-orchestrator/pom.xml ./
COPY services/2.workflow-orchestrator/src ./src
RUN --mount=type=cache,target=/root/.m2 mvn -B -DskipTests package

FROM eclipse-temurin:17-jre-alpine
WORKDIR /app
RUN addgroup -S workflow && adduser -S -G workflow workflow
COPY --from=build /build/target/workflow-orchestrator-1.0.0.jar ./app.jar
USER workflow
ENV SERVER_PORT=8002 JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=70"
EXPOSE 8002
ENTRYPOINT ["java", "-jar", "app.jar"]
