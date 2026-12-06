FROM python:3.12-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 MODEL_PATH=/opt/model
ENV PIP_DEFAULT_TIMEOUT=120 PIP_RETRIES=5
WORKDIR /opt/matcher
COPY services/5.matching_gap-analysis/requirements-runtime.lock /tmp/requirements-runtime.txt
COPY .local/wheels/ /tmp/wheels/
RUN if [ -f /tmp/wheels/torch-2.14.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl ]; then \
      echo 'a09987c95ec4cffdb6df798d3d641558110a334cfccce22f2f046d83142bc260  /tmp/wheels/torch-2.14.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl' | sha256sum -c - \
      && if [ -f /tmp/wheels/wheelhouse.complete ]; then \
           pip install --no-cache-dir --no-index --find-links /tmp/wheels -r /tmp/wheels/linux-lock.txt; \
         else pip install --no-cache-dir /tmp/wheels/torch-2.14.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl; fi; \
    else pip install --no-cache-dir torch==2.14.0 --index-url https://download.pytorch.org/whl/cpu; fi \
    && if [ -f /tmp/wheels/wheelhouse.complete ]; then pip check; \
       else pip install --no-cache-dir -r /tmp/requirements-runtime.txt; fi \
    && rm -rf /tmp/wheels
COPY packages /opt/packages
RUN pip install --no-cache-dir --no-deps --no-build-isolation /opt/packages
RUN useradd --create-home matcher
COPY --chown=matcher:matcher .local/models/multilingual-e5-small /opt/model
COPY services/5.matching_gap-analysis/app ./app
COPY services/5.matching_gap-analysis/scripts/evaluate_matching.py ./scripts/evaluate_matching.py
COPY services/5.matching_gap-analysis/tests/evaluation ./tests/evaluation
USER matcher
EXPOSE 8005
HEALTHCHECK --interval=15s --timeout=5s --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8005/ready', timeout=4)"
CMD ["python", "-m", "uvicorn", "app.jd_main:app", "--host", "0.0.0.0", "--port", "8005"]
