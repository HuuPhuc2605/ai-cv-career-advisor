FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY sevices/4.document_parser-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY packages /opt/packages
RUN pip install --no-cache-dir --no-deps /opt/packages
COPY sevices/4.document_parser-service/app ./app
RUN useradd --create-home parser && chown -R parser:parser /app
USER parser

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
