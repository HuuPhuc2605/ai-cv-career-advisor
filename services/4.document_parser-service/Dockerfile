FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=8

COPY services/4.document_parser-service/requirements.txt .
RUN pip install --no-cache-dir --prefer-binary --timeout 120 --retries 8 -r requirements.txt

COPY packages /opt/packages
RUN pip install --no-cache-dir --no-deps --timeout 120 --retries 8 /opt/packages
COPY services/4.document_parser-service/app ./app
RUN useradd --create-home parser && chown -R parser:parser /app
USER parser

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
