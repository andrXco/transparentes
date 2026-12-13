FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home appuser
COPY bot.py consultas.py formatters.py pilot.py assessment.py ./
USER appuser
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn bot:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
