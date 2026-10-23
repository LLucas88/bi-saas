ARG BASE=python:3.12-slim
FROM ${BASE}
USER root
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.156.8 httpx==0.28.1 psycopg[binary]==3.3.6 alembic==1.20.0 pytest==9.1.1 python-multipart==0.0.22 uvicorn==0.54.0 SQLAlchemy==2.0.55
COPY . /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
CMD ["python", "-m", "uvicorn", "receiver:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
