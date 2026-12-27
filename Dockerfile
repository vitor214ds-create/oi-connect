FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ZFLOW_CONTAINER=1 ZFLOW_DATA=/var/lib/zflow HOME=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core ca-certificates && rm -rf /var/lib/apt/lists/* && useradd -u 10001 -M zflow && install -d -o zflow -g zflow /var/lib/zflow
WORKDIR /opt/studio
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app.py backup.py core.py google_login.py media_engine.py schedule.py social.py start.py worker.py ./
COPY static/ ./static/
USER 10001:10001
VOLUME /var/lib/zflow
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD python -c "import urllib.request,json,os; d=json.load(urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/health', timeout=3)); assert all(d.values())"
CMD ["python","start.py","--no-browser"]
