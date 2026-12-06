FROM python:3.12-slim
WORKDIR /srv
COPY packages /packages
COPY services/7.cv-builder-service/requirements.txt .
RUN pip install --no-cache-dir --retries 10 --timeout 30 -r requirements.txt /packages
COPY services/7.cv-builder-service/app ./app
RUN useradd --create-home builder
USER builder
EXPOSE 8007
HEALTHCHECK --interval=20s --timeout=25s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8007/ready',timeout=20)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8007", "--no-access-log"]
