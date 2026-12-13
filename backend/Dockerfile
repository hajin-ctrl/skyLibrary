FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt backend/requirements-content.txt /tmp/
RUN python -m pip install --no-cache-dir --upgrade pip==26.2.2 && pip install --no-cache-dir -r /tmp/requirements.txt -r /tmp/requirements-content.txt && pip check && useradd --create-home --uid 10001 appuser
COPY backend /app/backend
COPY ai /app/ai
COPY scripts/verify_task17_pg.py scripts/task17_rag.py scripts/task17_privacy_cleanup.py scripts/task14_admin.py scripts/task13_emergency.py scripts/task12_live.py scripts/task11_agent.py scripts/task10_rag.py scripts/verify_task10_db.py scripts/probe_dependencies.py scripts/verify_task06_db.py scripts/auth_test_admin.py scripts/verify_task07_db.py scripts/verify_task08_db.py scripts/task08_fixture.py scripts/task09_content.py scripts/verify_task09_db.py /app/scripts/
COPY scripts/verify_task21_pg.py scripts/verify_task18_pg_refresh.py scripts/task20_operator.py scripts/task20_retention.py scripts/task20_fcm_validate.py scripts/task21_environment.py /app/scripts/
RUN mkdir -p /app/data/raw && chown -R appuser:appuser /app/data
USER appuser
CMD ["python","-m","uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
