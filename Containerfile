FROM docker.io/library/python:3.12.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src DB_PATH=/app/data/study.sqlite3
COPY requirements.txt requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY src ./src
COPY app.py ./app.py
COPY tests ./tests
COPY examples ./examples
COPY scripts ./scripts
COPY models/model_manifest.json ./models/model_manifest.json
RUN mkdir -p /app/data /app/results
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"
CMD ["streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8501","--server.headless=true","--browser.gatherUsageStats=false"]
