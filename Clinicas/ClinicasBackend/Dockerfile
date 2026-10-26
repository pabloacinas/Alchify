FROM python:3.11-slim@sha256:e88e9763f943ec1834f992a4b51e0f24500486803e8bc534e5767af9ea65f6ce
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app PORT=8080
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 clinics
COPY alchify_clinics ./alchify_clinics
COPY scripts ./scripts
COPY examples ./examples
USER clinics
EXPOSE 8080
CMD ["sh","-c","exec uvicorn alchify_clinics.telephony.server:app --host 0.0.0.0 --port ${PORT} --workers 1"]
