FROM python:3.12-slim
WORKDIR /srv
COPY packages /packages
COPY services/6.advisor_chatbot-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt /packages
COPY services/6.advisor_chatbot-service/app ./app
RUN useradd --create-home advisor
USER advisor
EXPOSE 8003
HEALTHCHECK --interval=20s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8003/ready',timeout=4)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003", "--no-access-log"]
